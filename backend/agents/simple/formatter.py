from datetime import datetime
from typing import Any, Dict, List

from backend.agents.base import AgentBase
from backend.agents.registry import register_agent


@register_agent("formatter")
class FormatterAgent(AgentBase):
    """
    Agent qui :
    - Nettoie les chaînes
    - Convertit les dates
    - Formate les nombres
    - Génère une chaîne selon `template`
    - Combine automatiquement les données des parents (flatten)
    """

    # ----------------------------------------------------
    # VALIDATION CONFIG
    # ----------------------------------------------------
    def validate(self):
        cfg = self.config

        # template optionnel
        if "template" in cfg and not isinstance(cfg["template"], str):
            raise ValueError("template doit être une chaîne de caractères.")

        if "date_fields" in cfg and not isinstance(cfg["date_fields"], list):
            raise ValueError("date_fields doit être une liste.")

        if "input_date_formats" in cfg and not isinstance(cfg["input_date_formats"], list):
            raise ValueError("input_date_formats doit être une liste.")

        if "numeric_fields" in cfg and not isinstance(cfg["numeric_fields"], list):
            raise ValueError("numeric_fields doit être une liste.")

        if "decimals" in cfg and not isinstance(cfg["decimals"], int):
            raise ValueError("decimals doit être un entier.")

    # ----------------------------------------------------
    # HELPERS
    # ----------------------------------------------------
    def _strip_and_empty_to_none(self, value: Any) -> Any:
        if isinstance(value, str):
            if self.config.get("strip_strings", True):
                value = value.strip()
            if self.config.get("empty_to_none", True) and value == "":
                return None
        return value

    def _format_date(self, value: Any, field_name: str) -> Any:
        date_fields: List[str] = self.config.get("date_fields", [])
        if field_name not in date_fields:
            return value

        if value is None or not isinstance(value, str):
            return value

        input_formats: List[str] = self.config.get(
            "input_date_formats",
            ["%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"]
        )
        output_format: str = self.config.get("output_date_format", "%Y-%m-%d")

        for fmt in input_formats:
            try:
                dt = datetime.strptime(value, fmt)
                return dt.strftime(output_format)
            except ValueError:
                continue

        return value

    def _format_number(self, value: Any, field_name: str) -> Any:
        numeric_fields: List[str] = self.config.get("numeric_fields", [])
        if field_name not in numeric_fields:
            return value

        if value is None:
            return None

        if isinstance(value, str):
            v = value.replace(",", ".")
        else:
            v = value

        try:
            num = float(v)
        except (ValueError, TypeError):
            return value

        decimals: int = self.config.get("decimals", 2)
        as_string: bool = self.config.get("as_string", True)

        if as_string:
            return f"{num:.{decimals}f}"
        return round(num, decimals)

    # ----------------------------------------------------
    # RUN
    # ----------------------------------------------------
    def run(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        inputs = { "A": {...}, "B": {...} }
        On les combine automatiquement dans un seul dict.
        """
        if not isinstance(inputs, dict):
            raise ValueError("FormatterAgent attend un dictionnaire en entrée.")

        # ⭐ FLATTEN AUTOMATIQUE
        flat: Dict[str, Any] = {}
        for _, value in inputs.items():
            if isinstance(value, dict):
                flat.update(value)
            else:
                # cas extrême, on l'ajoute tel quel
                flat[str(_)] = value

        # ⭐ TEMPLATE STRING
        template = self.config.get("template")
        formatted_string = None

        if template:
            try:
                formatted_string = template.format(**flat)
            except Exception as e:
                formatted_string = f"[FORMAT ERROR: {repr(e)}]"

        # ⭐ APPLY FORMATTING RULES
        result: Dict[str, Any] = {}

        for key, value in flat.items():
            cleaned = self._strip_and_empty_to_none(value)
            cleaned = self._format_date(cleaned, key)
            cleaned = self._format_number(cleaned, key)
            result[key] = cleaned

        # ⭐ ADD TEMPLATE RESULT
        if formatted_string is not None:
            result["formatted"] = formatted_string

        return result
