# backend/agents/simple/__init__.py

# IMPORTANT : importer les agents pour que @register_agent soit exécuté
from .data_parser import DataParserAgent
from .formatter import FormatterAgent
from .api_caller import APICaller
from .calculator import CalcAgent
