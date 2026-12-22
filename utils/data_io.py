"""Data import/export utilities for Math Zen.

This module provides functionality to:
- Load data from CSV and JSON files
- Export data to CSV and JSON formats
- Preview and inspect datasets
- Validate data integrity
"""
from __future__ import annotations

import json
import re
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from rich.console import Console
from rich.table import Table
from rich.text import Text

from utils.lazy_import import LazyModule
from utils.serialization import atomic_text_file, checked_json, read_local
from utils.terminal import literal

pd = LazyModule("pandas")

console = Console()


_SIGNED_NUMBER = re.compile(r"[+-](?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")


def _csv_field(value):
    """Files opened in spreadsheets should display labels as text."""
    if isinstance(value, str):
        text = value.lstrip("\ufeff \n\r\t\v\f").strip()
        if text.startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")):
            if not _SIGNED_NUMBER.fullmatch(text):
                return "'" + value
    return value


def _check_table_shape(raw):
    # A short sparse list of records with disjoint column names can imply
    # a much larger dense frame. Check the union before calling pandas.
    fields = raw.values() if isinstance(raw, dict) else raw
    if not isinstance(raw, (list, dict)):
        raise ValueError("Use a list of rows or a dictionary of columns")
    names = set()
    width = 0
    for item in fields:
        if isinstance(item, dict):
            names.update(item)
        if isinstance(item, list):
            width = max(width, len(item))
        if max(width, len(names)) * len(raw) > 1_000_000:
            raise ValueError("Use a table with at most one million cells")


def _table_input(filepath: str) -> BytesIO:
    # Pandas treats URL strings as network requests. The app and its MCP
    # worker accept local CSV and JSON data only. Never infer compression.
    value = str(filepath)
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", value) or value.startswith(("//", "\\\\")):
        raise ValueError("Choose a local CSV or JSON file")
    return BytesIO(read_local(Path(filepath).expanduser()))


class DataManager:
    """Manages data import/export operations."""

    def __init__(self):
        """Initialize the data manager."""
        self.loaded_datasets = {}  # Store loaded datasets by name

    def load_csv(self, filepath: str, name: Optional[str] = None, **kwargs) -> pd.DataFrame:
        """Load data from a CSV file.

        Args:
            filepath: Path to the CSV file
            name: Optional name to store the dataset
            **kwargs: Additional arguments passed to pandas.read_csv

        Returns:
            DataFrame containing the loaded data

        Example:
            df = manager.load_csv('data.csv', name='mydata')
        """
        try:
            df = pd.read_csv(_table_input(filepath), **kwargs)

            # Store dataset if name provided
            if name:
                self.loaded_datasets[name] = df

            return df
        except FileNotFoundError:
            raise FileNotFoundError(f"CSV file not found: {filepath}")
        except Exception as e:
            raise ValueError(f"Error loading CSV: {e}")

    def load_json(self, filepath: str, name: Optional[str] = None, **kwargs) -> pd.DataFrame:
        """Load data from a JSON file.

        Args:
            filepath: Path to the JSON file
            name: Optional name to store the dataset
            **kwargs: Additional arguments passed to pandas.read_json

        Returns:
            DataFrame containing the loaded data

        Example:
            df = manager.load_json('data.json', name='mydata')
        """
        try:
            source = _table_input(filepath)
            if not kwargs.get("lines"):
                _check_table_shape(checked_json(source.getvalue()))
            df = pd.read_json(source, **kwargs)

            # Store dataset if name provided
            if name:
                self.loaded_datasets[name] = df

            return df
        except FileNotFoundError:
            raise FileNotFoundError(f"JSON file not found: {filepath}")
        except Exception as e:
            raise ValueError(f"Error loading JSON: {e}")

    def save_csv(self, data: Union[pd.DataFrame, List, Dict], filepath: str, **kwargs) -> None:
        """Save data to a CSV file.

        Args:
            data: DataFrame, list, or dictionary to save
            filepath: Path where to save the CSV
            **kwargs: Additional arguments passed to DataFrame.to_csv

        Example:
            manager.save_csv(df, 'output.csv', index=False)
        """
        try:
            # Convert to DataFrame if needed
            if not isinstance(data, pd.DataFrame):
                data = pd.DataFrame(data)

            # Set defaults
            kwargs.setdefault('index', False)

            # Keep the in-memory data and the lossless JSON alternative intact.
            safe = data.copy(deep=False)
            for position, dtype in enumerate(data.dtypes):
                if not pd.api.types.is_numeric_dtype(dtype):
                    safe.isetitem(position, data.iloc[:, position].map(_csv_field))
            safe.columns = safe.columns.map(_csv_field)
            if kwargs["index"]:
                safe.index = safe.index.map(_csv_field)
            with atomic_text_file(Path(filepath).expanduser()) as handle:
                safe.to_csv(handle, **kwargs)
        except Exception as e:
            raise ValueError(f"Error saving CSV: {e}")

    def save_json(self, data: Union[pd.DataFrame, List, Dict], filepath: str, **kwargs) -> None:
        """Save data to a JSON file.

        Args:
            data: DataFrame, list, or dictionary to save
            filepath: Path where to save the JSON
            **kwargs: Additional arguments passed to DataFrame.to_json or json.dump

        Example:
            manager.save_json(df, 'output.json', orient='records')
        """
        try:
            if isinstance(data, pd.DataFrame):
                # Set defaults for DataFrame
                kwargs.setdefault('orient', 'records')
                kwargs.setdefault('indent', 2)
                kwargs.setdefault("double_precision", 15)
                with atomic_text_file(Path(filepath).expanduser()) as handle:
                    data.to_json(handle, **kwargs)
            else:
                # Handle dict/list
                with atomic_text_file(Path(filepath).expanduser()) as f:
                    json.dump(data, f, indent=kwargs.get('indent', 2))

        except Exception as e:
            raise ValueError(f"Error saving JSON: {e}")

    def preview(self, data: Union[pd.DataFrame, str], rows: int = 10) -> None:
        """Preview a dataset in the console.

        Args:
            data: DataFrame or name of stored dataset
            rows: Number of rows to display

        Example:
            manager.preview('mydata', rows=5)
        """
        # Get DataFrame
        if isinstance(data, str):
            if data not in self.loaded_datasets:
                raise ValueError(f"Dataset '{data}' not found. Available: {list(self.loaded_datasets.keys())}")
            df = self.loaded_datasets[data]
        else:
            df = data

        # Create rich table
        table = Table(title=f"Data Preview (first {rows} rows)")

        # Add columns
        for col in df.columns:
            table.add_column(Text(literal(col)), style="cyan")

        # Add rows
        for _, row in df.head(rows).iterrows():
            table.add_row(*(Text(literal(val)) for val in row))

        console.print(table)

    def describe(self, data: Union[pd.DataFrame, str]) -> pd.DataFrame:
        """Get statistical summary of a dataset.

        Args:
            data: DataFrame or name of stored dataset

        Returns:
            DataFrame with statistical summary

        Example:
            summary = manager.describe('mydata')
        """
        # Get DataFrame
        if isinstance(data, str):
            if data not in self.loaded_datasets:
                raise ValueError(f"Dataset '{data}' not found")
            df = self.loaded_datasets[data]
        else:
            df = data

        return df.describe()

    def info(self, data: Union[pd.DataFrame, str]) -> Dict[str, Any]:
        """Get information about a dataset.

        Args:
            data: DataFrame or name of stored dataset

        Returns:
            Dictionary with dataset information

        Example:
            info = manager.info('mydata')
        """
        # Get DataFrame
        if isinstance(data, str):
            if data not in self.loaded_datasets:
                raise ValueError(f"Dataset '{data}' not found")
            df = self.loaded_datasets[data]
        else:
            df = data

        return {
            'shape': df.shape,
            'rows': df.shape[0],
            'columns': df.shape[1],
            'column_names': list(df.columns),
            'dtypes': {col: str(dtype) for col, dtype in df.dtypes.items()},
            'memory_usage': df.memory_usage(deep=True).sum(),
            'missing_values': df.isnull().sum().to_dict()
        }

    def get_dataset(self, name: str) -> pd.DataFrame:
        """Retrieve a stored dataset by name.

        Args:
            name: Name of the dataset

        Returns:
            DataFrame

        Raises:
            ValueError: If dataset not found
        """
        if name not in self.loaded_datasets:
            raise ValueError(f"Dataset '{name}' not found. Available: {list(self.loaded_datasets.keys())}")
        return self.loaded_datasets[name]

    def list_datasets(self) -> List[str]:
        """List all stored datasets.

        Returns:
            List of dataset names
        """
        return list(self.loaded_datasets.keys())

    def remove_dataset(self, name: str) -> None:
        """Remove a stored dataset.

        Args:
            name: Name of the dataset to remove
        """
        if name in self.loaded_datasets:
            del self.loaded_datasets[name]
            console.print("[green]✓[/green]", Text(f"Removed dataset '{literal(name)}'"))
        else:
            console.print("[yellow]⚠[/yellow]", Text(f"Dataset '{literal(name)}' not found"))


# Global data manager instance
_data_manager = None


def get_data_manager() -> DataManager:
    """Get the global data manager instance.

    Returns:
        DataManager instance
    """
    global _data_manager
    if _data_manager is None:
        _data_manager = DataManager()
    return _data_manager
