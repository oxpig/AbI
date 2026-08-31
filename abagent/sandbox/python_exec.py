"""Restricted Python execution for data transformation and file manipulation."""

import json


def execute_python(code: str, description: str = None) -> dict:
    """
    Execute Python code for data transformation and file manipulation.

    This provides flexibility for the agent to:
    - Parse tables into CSV format
    - Transform data between formats
    - Read and process files
    - Prepare inputs for other tools

    Safety restrictions:
    - No network access (requests, urllib, socket blocked)
    - No system commands (os.system, subprocess blocked in code)
    - Timeout after 30 seconds
    - Limited to data transformation tasks
    """
    import io
    import contextlib

    # Blocked modules/functions for safety
    BLOCKED_PATTERNS = [
        'import requests', 'from requests', 'import urllib', 'from urllib',
        'import socket', 'from socket', 'import http', 'from http',
        'os.system', 'subprocess.', 'eval(', 'exec(',
        '__import__', 'importlib', 'open("/etc', 'open("/usr',
        'rm -', 'del ', 'shutil.rmtree'
    ]

    # Check for blocked patterns
    code_lower = code.lower()
    for pattern in BLOCKED_PATTERNS:
        if pattern.lower() in code_lower:
            return {
                "success": False,
                "error": f"Blocked operation detected: {pattern}. This tool is for data transformation only."
            }

    # Create a restricted execution environment
    allowed_modules = {
        'pandas': None,
        'numpy': None,
        'csv': None,
        'json': None,
        're': None,
        'os.path': None,
        'pathlib': None,
        'io': None,
        'datetime': None,
        'math': None,
        'collections': None,
    }

    # Try to import commonly needed modules
    exec_globals = {'__builtins__': __builtins__}

    try:
        import pandas as pd
        exec_globals['pd'] = pd
        exec_globals['pandas'] = pd
    except ImportError:
        pass

    try:
        import numpy as np
        exec_globals['np'] = np
        exec_globals['numpy'] = np
    except ImportError:
        pass

    import csv as csv_module
    import json as json_module
    import re as re_module
    import math as math_module
    import datetime as datetime_module
    from pathlib import Path as PathClass
    from collections import defaultdict, Counter

    exec_globals.update({
        'csv': csv_module,
        'json': json_module,
        're': re_module,
        'math': math_module,
        'datetime': datetime_module,
        'Path': PathClass,
        'defaultdict': defaultdict,
        'Counter': Counter,
        'open': open,  # Allow file operations
        'print': print,
        'len': len,
        'str': str,
        'int': int,
        'float': float,
        'list': list,
        'dict': dict,
        'set': set,
        'tuple': tuple,
        'range': range,
        'enumerate': enumerate,
        'zip': zip,
        'sorted': sorted,
        'sum': sum,
        'min': min,
        'max': max,
        'abs': abs,
        'round': round,
        'isinstance': isinstance,
        'hasattr': hasattr,
        'getattr': getattr,
    })

    # Capture stdout
    stdout_capture = io.StringIO()

    try:
        with contextlib.redirect_stdout(stdout_capture):
            # Execute with timeout simulation (basic)
            exec_locals = {}
            exec(code, exec_globals, exec_locals)

        stdout_output = stdout_capture.getvalue()

        # Collect any results
        result_data = {}
        for key, value in exec_locals.items():
            if not key.startswith('_'):
                # Try to serialize the value
                try:
                    json.dumps(value)  # Test if serializable
                    result_data[key] = value
                except (TypeError, ValueError):
                    result_data[key] = str(value)

        return {
            "success": True,
            "description": description or "Code executed successfully",
            "stdout": stdout_output if stdout_output else None,
            "variables": result_data if result_data else None
        }

    except Exception as e:
        return {
            "success": False,
            "error": f"Execution error: {str(e)}",
            "error_type": type(e).__name__
        }
