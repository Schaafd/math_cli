"""
Unit Conversions Plugin

Provides various unit conversion operations for length, weight, temperature,
area, volume, and other common measurements.
"""

from core.base_operations import NumericOperation

# Use the same definitions in each direction. Volumes are US liquid units.
METERS_PER_INCH = 0.0254
METERS_PER_FOOT = 12 * METERS_PER_INCH
KM_PER_MILE = 1.609344
GRAMS_PER_POUND = 453.59237
GRAMS_PER_OUNCE = GRAMS_PER_POUND / 16
LITERS_PER_GALLON = 3.785411784
LITERS_PER_QUART = LITERS_PER_GALLON / 4
ML_PER_FLUID_OUNCE = 1000 * LITERS_PER_GALLON / 128
M2_PER_FT2 = METERS_PER_FOOT**2
M2_PER_ACRE = 43560 * M2_PER_FT2
MPS_PER_MPH = KM_PER_MILE / 3.6


# Temperature Conversions
class CelsiusToFahrenheitOperation(NumericOperation):
    name = "celsius_to_fahrenheit"
    category = "conversion"
    args = ["celsius"]
    help = "Convert Celsius to Fahrenheit"

    @classmethod
    def execute(cls, celsius):
        return (celsius * 9 / 5) + 32


class FahrenheitToCelsiusOperation(NumericOperation):
    name = "fahrenheit_to_celsius"
    category = "conversion"
    args = ["fahrenheit"]
    help = "Convert Fahrenheit to Celsius"

    @classmethod
    def execute(cls, fahrenheit):
        return (fahrenheit - 32) * 5 / 9


class CelsiusToKelvinOperation(NumericOperation):
    name = "celsius_to_kelvin"
    category = "conversion"
    args = ["celsius"]
    help = "Convert Celsius to Kelvin"

    @classmethod
    def execute(cls, celsius):
        return celsius + 273.15


class KelvinToCelsiusOperation(NumericOperation):
    name = "kelvin_to_celsius"
    category = "conversion"
    args = ["kelvin"]
    help = "Convert Kelvin to Celsius"

    @classmethod
    def execute(cls, kelvin):
        if kelvin < 0:
            raise ValueError("Kelvin temperature cannot be negative")
        return kelvin - 273.15


class FahrenheitToKelvinOperation(NumericOperation):
    name = "fahrenheit_to_kelvin"
    category = "conversion"
    args = ["fahrenheit"]
    help = "Convert Fahrenheit to Kelvin"

    @classmethod
    def execute(cls, fahrenheit):
        celsius = (fahrenheit - 32) * 5 / 9
        return celsius + 273.15


class KelvinToFahrenheitOperation(NumericOperation):
    name = "kelvin_to_fahrenheit"
    category = "conversion"
    args = ["kelvin"]
    help = "Convert Kelvin to Fahrenheit"

    @classmethod
    def execute(cls, kelvin):
        if kelvin < 0:
            raise ValueError("Kelvin temperature cannot be negative")
        celsius = kelvin - 273.15
        return (celsius * 9 / 5) + 32


# Length Conversions
class MetersToFeetOperation(NumericOperation):
    name = "meters_to_feet"
    category = "conversion"
    args = ["meters"]
    help = "Convert meters to feet"

    @classmethod
    def execute(cls, meters):
        return meters / METERS_PER_FOOT


class FeetToMetersOperation(NumericOperation):
    name = "feet_to_meters"
    category = "conversion"
    args = ["feet"]
    help = "Convert feet to meters"

    @classmethod
    def execute(cls, feet):
        return feet * METERS_PER_FOOT


class MetersToInchesOperation(NumericOperation):
    name = "meters_to_inches"
    category = "conversion"
    args = ["meters"]
    help = "Convert meters to inches"

    @classmethod
    def execute(cls, meters):
        return meters / METERS_PER_INCH


class InchesToMetersOperation(NumericOperation):
    name = "inches_to_meters"
    category = "conversion"
    args = ["inches"]
    help = "Convert inches to meters"

    @classmethod
    def execute(cls, inches):
        return inches * METERS_PER_INCH


class KilometersToMilesOperation(NumericOperation):
    name = "kilometers_to_miles"
    category = "conversion"
    args = ["kilometers"]
    help = "Convert kilometers to miles"

    @classmethod
    def execute(cls, kilometers):
        return kilometers / KM_PER_MILE


class MilesToKilometersOperation(NumericOperation):
    name = "miles_to_kilometers"
    category = "conversion"
    args = ["miles"]
    help = "Convert miles to kilometers"

    @classmethod
    def execute(cls, miles):
        return miles * KM_PER_MILE


class CentimetersToInchesOperation(NumericOperation):
    name = "centimeters_to_inches"
    category = "conversion"
    args = ["centimeters"]
    help = "Convert centimeters to inches"

    @classmethod
    def execute(cls, centimeters):
        return centimeters / 2.54


class InchesToCentimetersOperation(NumericOperation):
    name = "inches_to_centimeters"
    category = "conversion"
    args = ["inches"]
    help = "Convert inches to centimeters"

    @classmethod
    def execute(cls, inches):
        return inches * 2.54


# Weight/Mass Conversions
class KilogramsToPoundsOperation(NumericOperation):
    name = "kilograms_to_pounds"
    category = "conversion"
    args = ["kilograms"]
    help = "Convert kilograms to pounds"

    @classmethod
    def execute(cls, kilograms):
        return kilograms / (GRAMS_PER_POUND / 1000)


class PoundsToKilogramsOperation(NumericOperation):
    name = "pounds_to_kilograms"
    category = "conversion"
    args = ["pounds"]
    help = "Convert pounds to kilograms"

    @classmethod
    def execute(cls, pounds):
        return pounds * (GRAMS_PER_POUND / 1000)


class GramsToPoundsOperation(NumericOperation):
    name = "grams_to_pounds"
    category = "conversion"
    args = ["grams"]
    help = "Convert grams to pounds"

    @classmethod
    def execute(cls, grams):
        return grams / GRAMS_PER_POUND


class PoundsToGramsOperation(NumericOperation):
    name = "pounds_to_grams"
    category = "conversion"
    args = ["pounds"]
    help = "Convert pounds to grams"

    @classmethod
    def execute(cls, pounds):
        return pounds * GRAMS_PER_POUND


class GramsToOuncesOperation(NumericOperation):
    name = "grams_to_ounces"
    category = "conversion"
    args = ["grams"]
    help = "Convert grams to ounces"

    @classmethod
    def execute(cls, grams):
        return grams / GRAMS_PER_OUNCE


class OuncesToGramsOperation(NumericOperation):
    name = "ounces_to_grams"
    category = "conversion"
    args = ["ounces"]
    help = "Convert ounces to grams"

    @classmethod
    def execute(cls, ounces):
        return ounces * GRAMS_PER_OUNCE


# Volume Conversions
class LitersToGallonsOperation(NumericOperation):
    name = "liters_to_gallons"
    category = "conversion"
    args = ["liters"]
    help = "Convert liters to US gallons"

    @classmethod
    def execute(cls, liters):
        return liters / LITERS_PER_GALLON


class GallonsToLitersOperation(NumericOperation):
    name = "gallons_to_liters"
    category = "conversion"
    args = ["gallons"]
    help = "Convert US gallons to liters"

    @classmethod
    def execute(cls, gallons):
        return gallons * LITERS_PER_GALLON


class LitersToQuartsOperation(NumericOperation):
    name = "liters_to_quarts"
    category = "conversion"
    args = ["liters"]
    help = "Convert liters to US quarts"

    @classmethod
    def execute(cls, liters):
        return liters / LITERS_PER_QUART


class QuartsToLitersOperation(NumericOperation):
    name = "quarts_to_liters"
    category = "conversion"
    args = ["quarts"]
    help = "Convert US quarts to liters"

    @classmethod
    def execute(cls, quarts):
        return quarts * LITERS_PER_QUART


class MillilitersToFluidOuncesOperation(NumericOperation):
    name = "milliliters_to_fluid_ounces"
    category = "conversion"
    args = ["milliliters"]
    help = "Convert milliliters to US fluid ounces"

    @classmethod
    def execute(cls, milliliters):
        return milliliters / ML_PER_FLUID_OUNCE


class FluidOuncesToMillilitersOperation(NumericOperation):
    name = "fluid_ounces_to_milliliters"
    category = "conversion"
    args = ["fluid_ounces"]
    help = "Convert US fluid ounces to milliliters"

    @classmethod
    def execute(cls, fluid_ounces):
        return fluid_ounces * ML_PER_FLUID_OUNCE


# Area Conversions
class SquareMetersToSquareFeetOperation(NumericOperation):
    name = "square_meters_to_square_feet"
    category = "conversion"
    args = ["square_meters"]
    help = "Convert square meters to square feet"

    @classmethod
    def execute(cls, square_meters):
        return square_meters / M2_PER_FT2


class SquareFeetToSquareMetersOperation(NumericOperation):
    name = "square_feet_to_square_meters"
    category = "conversion"
    args = ["square_feet"]
    help = "Convert square feet to square meters"

    @classmethod
    def execute(cls, square_feet):
        return square_feet * M2_PER_FT2


class AcresToSquareMetersOperation(NumericOperation):
    name = "acres_to_square_meters"
    category = "conversion"
    args = ["acres"]
    help = "Convert acres to square meters"

    @classmethod
    def execute(cls, acres):
        return acres * M2_PER_ACRE


class SquareMetersToAcresOperation(NumericOperation):
    name = "square_meters_to_acres"
    category = "conversion"
    args = ["square_meters"]
    help = "Convert square meters to acres"

    @classmethod
    def execute(cls, square_meters):
        return square_meters / M2_PER_ACRE


# Speed Conversions
class MetersPerSecondToMilesPerHourOperation(NumericOperation):
    name = "mps_to_mph"
    category = "conversion"
    args = ["meters_per_second"]
    help = "Convert meters per second to miles per hour"

    @classmethod
    def execute(cls, meters_per_second):
        return meters_per_second / MPS_PER_MPH


class MilesPerHourToMetersPerSecondOperation(NumericOperation):
    name = "mph_to_mps"
    category = "conversion"
    args = ["miles_per_hour"]
    help = "Convert miles per hour to meters per second"

    @classmethod
    def execute(cls, miles_per_hour):
        return miles_per_hour * MPS_PER_MPH


class KilometersPerHourToMilesPerHourOperation(NumericOperation):
    name = "kph_to_mph"
    category = "conversion"
    args = ["kilometers_per_hour"]
    help = "Convert kilometers per hour to miles per hour"

    @classmethod
    def execute(cls, kilometers_per_hour):
        return kilometers_per_hour / KM_PER_MILE


class MilesPerHourToKilometersPerHourOperation(NumericOperation):
    name = "mph_to_kph"
    category = "conversion"
    args = ["miles_per_hour"]
    help = "Convert miles per hour to kilometers per hour"

    @classmethod
    def execute(cls, miles_per_hour):
        return miles_per_hour * KM_PER_MILE


# Energy Conversions
class JoulesToCaloriesOperation(NumericOperation):
    name = "joules_to_calories"
    category = "conversion"
    args = ["joules"]
    help = "Convert joules to calories"

    @classmethod
    def execute(cls, joules):
        return joules / 4.184


class CaloriesToJoulesOperation(NumericOperation):
    name = "calories_to_joules"
    category = "conversion"
    args = ["calories"]
    help = "Convert calories to joules"

    @classmethod
    def execute(cls, calories):
        return calories * 4.184


class KilowattHoursToJoulesOperation(NumericOperation):
    name = "kwh_to_joules"
    category = "conversion"
    args = ["kilowatt_hours"]
    help = "Convert kilowatt-hours to joules"

    @classmethod
    def execute(cls, kilowatt_hours):
        return kilowatt_hours * 3600000


class JoulesToKilowattHoursOperation(NumericOperation):
    name = "joules_to_kwh"
    category = "conversion"
    args = ["joules"]
    help = "Convert joules to kilowatt-hours"

    @classmethod
    def execute(cls, joules):
        return joules / 3600000


# Time uses the Julian year. Storage commands retain MathCLI's binary (1024) scale.
# The international pound and inch constants keep the pressure conversions reciprocal.
_PASCALS_PER_PSI = GRAMS_PER_POUND / 1000 * 9.80665 / METERS_PER_INCH**2
_LINEAR_UNITS = {
    "hours_to_seconds": ("hours", 3600, 1, "hours to seconds"),
    "minutes_to_seconds": ("minutes", 60, 1, "minutes to seconds"),
    "days_to_hours": ("days", 24, 1, "days to hours"),
    "weeks_to_days": ("weeks", 7, 1, "weeks to days"),
    "years_to_days": ("years", 365.25, 1, "Julian years to days (365.25 days per year)"),
    "seconds_to_milliseconds": ("seconds", 1000, 1, "seconds to milliseconds"),
    "psi_to_pascal": ("psi", _PASCALS_PER_PSI, 1, "pounds per square inch to pascals"),
    "pascal_to_psi": ("pascal", 1, _PASCALS_PER_PSI, "pascals to pounds per square inch"),
    "bar_to_pascal": ("bar", 100000, 1, "bar to pascals"),
    "pascal_to_bar": ("pascal", 1, 100000, "pascals to bar"),
}
for _exponent, _unit in enumerate(("kb", "mb", "gb", "tb"), start=1):
    _size = 1024**_exponent
    _label = _unit[0].upper() + "iB"
    _LINEAR_UNITS[f"{_unit}_to_bytes"] = (_unit, _size, 1, f"{_label} to bytes ({_size} bytes)")
    _LINEAR_UNITS[f"bytes_to_{_unit}"] = ("bytes", 1, _size, f"bytes to {_label} ({_size} bytes)")


def _linear_operation(command, argument, multiplier, divisor, description):
    class Conversion(NumericOperation):
        name = command
        category = "conversion"
        args = [argument]
        help = f"Convert {description}"

        @classmethod
        def execute(cls, value):
            scaled = value * multiplier
            return scaled if divisor == 1 else scaled / divisor

    return Conversion


# Publish classes through the same discovery interface as the other conversions.
for _command, _spec in _LINEAR_UNITS.items():
    _class_name = _command.title().replace("_", "") + "Operation"
    globals()[_class_name] = _linear_operation(_command, *_spec)
