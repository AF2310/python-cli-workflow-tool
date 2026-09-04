import subprocess
import sys
from rich.console import Console

def copy_to_clipboard(text: str, console: Console) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        console.print("  [green]OK[/green] Prompt copied to clipboard via pyperclip!")
        return True
    except ImportError:
        pass

    try:
        if sys.platform == "win32":
            process = subprocess.Popen(["clip"], stdin=subprocess.PIPE, shell=True)
            process.communicate(input=text.encode("utf-16le"))
            console.print("  [green]OK[/green] Prompt copied to clipboard!")
            return True
        elif sys.platform == "darwin":
            process = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
            process.communicate(input=text.encode("utf-8"))
            console.print("  [green]OK[/green] Prompt copied to clipboard!")
            return True
        elif sys.platform.startswith("linux"):
            process = subprocess.Popen(["xclip", "-selection", "clipboard"], stdin=subprocess.PIPE)
            process.communicate(input=text.encode("utf-8"))
            console.print("  [green]OK[/green] Prompt copied to clipboard!")
            return True
    except Exception as e:
        console.print(f"  [yellow]Warning: Could not copy to clipboard. ({e})[/yellow]")
        
    return False
