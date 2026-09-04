import os
import json
import urllib.request
from rich.console import Console
from rich.panel import Panel

def execute_with_llm(prompt: str, console: Console) -> bool:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        console.print("  [yellow]Warning: OPENAI_API_KEY is not set. Cannot execute prompt.[/yellow]")
        return False
        
    url = "https://api.openai.com/v1/chat/completions"
    data = {
        "model": "gpt-4o-mini",
        "messages": [
            {"role": "system", "content": "You are an expert software engineer and project manager AI assistant."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.7
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    
    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers=headers, method="POST")
    
    console.print("\n  [dim]Calling OpenAI API...[/dim]")
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode("utf-8"))
            content = result["choices"][0]["message"]["content"]
            console.print(Panel(content, title="[bold blue]AI Response[/bold blue]"))
            return True
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode('utf-8')
        console.print(f"  [bold red]API Error {e.code}:[/bold red] {error_msg}")
        return False
    except Exception as e:
        console.print(f"  [bold red]LLM Execution Failed:[/bold red] {e}")
        return False
