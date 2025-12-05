from backend.agents.base import AgentBase
from backend.agents.registry import register_agent

@register_agent("calculator")
class CalcAgent(AgentBase):

    def validate(self):
        expr = self.config.get("expression")
        if not expr:
            raise ValueError("Missing 'expression' in config.")
        # On ne bloque plus les lettres → on vérifie simplement que
        # l'expression ne contient pas de mots dangereux.
        forbidden = ["__import__", "exec", "eval", "open", "os.", "sys."]
        if any(f in expr for f in forbidden):
            raise ValueError("Forbidden expression for security reasons.")

    def run(self, inputs):
        expr = self.config.get("expression")

        # Variables disponibles dans eval()
        safe_context = {
            "inputs": inputs,
            "len": len,            # autoriser len()
            "min": min,
            "max": max,
            "sum": sum,
        }

        try:
            result = eval(expr, {"__builtins__": {}}, safe_context)
            return {"result": result}
        except Exception as e:
            return {"error": str(e)}