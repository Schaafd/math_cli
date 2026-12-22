"""Exact operations use the same bounded engine bundled with Math Zen."""

from core.base_operations import MathOperation
from core.symbolic_catalog import FORMS, Form


def _make_operation(name: str, form: Form):
    def execute(*values):
        from core.zen_symbolic import calculate
        from utils.results import SymbolicText

        details = calculate(name, [str(value) for value in values])
        return SymbolicText(details["answer"], details)

    fields = list(form.fields)
    for index in range(1, form.optional + 1):
        fields[-index] = "?" + fields[-index]
    title = "".join(word.title() for word in name.split("_")) + "Operation"
    return type(
        title,
        (MathOperation,),
        {
            "__module__": __name__,
            "name": name,
            "args": fields,
            "help": form.help,
            "category": "calculus",
            "preserve_literals": True,
            "alternate_args": (("coefficient", "exponent"),)
            if name == "integrate_symbolic"
            else (),
            "execute": staticmethod(execute),
        },
    )


for _name, _form in FORMS.items():
    globals()[_name] = _make_operation(_name, _form)

integrate_symbolic = _make_operation(
    "integrate_symbolic",
    Form(
        "Antiderivative",
        ("expression", "variable"),
        ("sin(x)", "x"),
        "Return an antiderivative, omitting the arbitrary integration constant",
    ),
)
