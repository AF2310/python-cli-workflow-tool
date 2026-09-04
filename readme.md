# AutoPM: Workflow Orchestrator

AutoPM is a lightweight, zero-dependency CLI tool . It automates orkflows and integrates  with GitHub/GitLab, and orchestrates direct communications with Large Language Models (LLMs) to generate coding plans directly in your terminal.

---

##  Quick Start Guide

Follow these steps to configure AutoPM for your project.

### 1. Initial Setup (Configuration)
Run the initialization wizard to securely set up your API keys. 
```bash
python auto_pm.py init
```
*You will be prompted to enter your `GITHUB_TOKEN`, `GITLAB_TOKEN`, and `OPENAI_API_KEY`. You can leave any of them blank if you don't intend to use that specific platform.*

### 2. Install Git Hooks (Optional but Recommended)
Automate AutoPM to react to your coding sessions. This command installs a post-commit hook that automatically generates an AI follow-up task every time you commit code.
```bash
python auto_pm.py install-automation
```

---

##  Step-by-Step Daily Workflow

### Step 1: Start a New Sprint
At the beginning of your development cycle, generate a new sprint with automated point estimations.
```bash
python auto_pm.py auto-sprint --length 14
```
*(This creates an active 14-day sprint and syncs milestones/issues to your connected platform).*

### Step 2: Start a Coding Session
When you sit down to code, tell the AI what you want to build. AutoPM will generate a structured coding plan and execute it against the LLM directly in your terminal.
```bash
python auto_pm.py session-start --project-goal "Implement user authentication" --execute
```
* Note: Use `--copy` instead of `--execute` if you prefer to copy the prompt to your clipboard and paste it manually into Cursor or ChatGPT.*

### Step 3: Monitor Your Progress
View your active sprint details, top 5 recent commits, and open CodeQL security alerts in a beautiful terminal UI.
```bash
python auto_pm.py dashboard
```

### Step 4: Finish the Sprint
At the end of your sprint, close it out. AutoPM will calculate your velocity and append it to your historical data.
```bash
python auto_pm.py retrospective
```

---

##  Useful Utility Commands

- **List Backlog**: Pull your top open issues directly from GitHub/GitLab.
  ```bash
  python auto_pm.py backlog
  ```
- **Manage Hooks**: Check the status of or uninstall your AutoPM git hooks.
  ```bash
  python auto_pm.py hooks-status
  python auto_pm.py hooks-uninstall
  ```
- **Template Customization**: AutoPM's AI prompts are fully customizable. Check available template variables using:
  ```bash
  python auto_pm.py templates-info
  ```
  *(To override defaults, create your own markdown templates in `.autopm/templates/`)*
- **CI/CD Pipeline Setup**: Automatically generate and configure a CI/CD workflow file for security scanning and build pipelines.
  ```bash
  python auto_pm.py setup-workflow
  ```

##  Security Requirements
For the `dashboard` and `security-review` commands to pull CodeQL data, ensure your GitHub repository has GitHub Advanced Security (GHAS) enabled and a CodeQL workflow active.
