import os
import time
import requests
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from github import Github
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = FastAPI()

# Configuration
AIPIPE_TOKEN = os.getenv("AIPIPE_TOKEN")
AIPIPE_EMAIL = os.getenv("AIPIPE_EMAIL")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_USERNAME = os.getenv("GITHUB_USERNAME")
SECRET_KEY = os.getenv("SECRET_KEY")

github_client = Github(GITHUB_TOKEN)

MIT_LICENSE = """MIT License

Copyright (c) 2024

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE."""


def generate_code_with_gemini(brief, checks, attachments):
    """Generate HTML code using Gemini via AIPipe OpenRouter"""
    
    prompt = f"""You are an expert web developer. Create a complete, production-ready, single-file HTML application.

BRIEF: {brief}

REQUIREMENTS/CHECKS THAT MUST PASS:
{chr(10).join([f"- {check}" for check in checks])}
"""
    
    if attachments:
        prompt += "\n\nATTACHMENTS PROVIDED:\n"
        for att in attachments:
            prompt += f"- {att['name']}: {att['url'][:100]}...\n"
        prompt += "\nParse and use these attachments in your code.\n"
    
    prompt += """
CRITICAL INSTRUCTIONS:
1. Return ONLY complete, valid HTML code
2. Embed ALL CSS and JavaScript in the HTML file
3. Use CDN links for external libraries (Bootstrap, jQuery, marked.js, etc.)
4. Make sure EVERY check listed above will pass
5. Handle edge cases and errors properly
6. If attachments are data URIs, fetch and parse them correctly
7. Make it professional and production-ready
8. No explanations, no markdown formatting, just pure HTML code

START YOUR RESPONSE WITH: <!DOCTYPE html>
"""

    url = "https://aipipe.org/openrouter/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {AIPIPE_TOKEN}",
        "Content-Type": "application/json"
    }
    models = [
        "google/gemini-flash-1.5",
        "openai/gpt-4o-mini",
        "anthropic/claude-3-haiku"
    ]
    
    for model in models:
        try:
            print(f"🔄 Trying model: {model}...")
            
            data = {
                "model": model,
                "messages": [
                    {"role": "user", "content": prompt}
                ]
            }
            
            response = requests.post(url, headers=headers, json=data, timeout=90)
            
            print(f"📡 API Response Status: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                
               
                generated_code = result["choices"][0]["message"]["content"]
                
                if "```html" in generated_code:
                    generated_code = generated_code.split("```html")[1].split("```")[0].strip()
                elif "```" in generated_code:
                    generated_code = generated_code.split("```")[1].split("```")[0].strip()
                
                print(f"Generated {len(generated_code)} characters of code using {model}")
                return generated_code
            else:
                print(f"Model {model} failed with status {response.status_code}")
                print(f"Response: {response.text[:200]}")
                
        except Exception as e:
            print(f"Model {model} error: {e}")
            continue
    
    raise Exception("All AI models failed. Please check your AIPipe token and credits.")


def create_github_repo(repo_name, html_code, brief, task_data):
    """Create GitHub repository and push all files"""
    
    print(f"Creating repository: {repo_name}")
    
    try:
        user = github_client.get_user()
        
        repo = user.create_repo(
            name=repo_name,
            description=f"Auto-generated app for task: {task_data.get('task', 'unknown')}",
            private=False,
            auto_init=False
        )
        
        print(f"Repository created: {repo.html_url}")

        time.sleep(3)
        
        readme_content = f"""# {repo_name}

## Summary
This application was automatically generated by an LLM-powered deployment system for the LLM Code Deployment project.

## Task Brief
{brief}

## Requirements Met
{chr(10).join([f"- {check}" for check in task_data.get('checks', [])])}

## Setup
This is a static web application hosted on GitHub Pages. No setup required - just visit the GitHub Pages URL.

## Usage
1. Visit the GitHub Pages URL
2. The application will load automatically
3. Follow the on-screen instructions

## Code Explanation
The application is built as a single-page HTML application with:
- Embedded CSS for styling
- Embedded JavaScript for functionality
- CDN-loaded libraries for additional features
- Responsive design that works on all devices

All code is self-contained in `index.html` for easy deployment and maintenance.

## Technical Details
- **Generated by:** LLM (Gemini via AIPipe)
- **Deployment:** GitHub Pages
- **Framework:** Vanilla HTML/CSS/JavaScript
- **Libraries:** Loaded from CDN as needed

## License
MIT License - See LICENSE file for full details.

---

*This project was created as part of the LLM Code Deployment assignment.*
"""

        repo.create_file("index.html", "Initial commit: Add generated application", html_code)
        repo.create_file("LICENSE", "Add MIT License", MIT_LICENSE)
        repo.create_file("README.md", "Add comprehensive README", readme_content)
        
        print("Files pushed to repository")

        commits = list(repo.get_commits())
        latest_commit_sha = commits[0].sha
        
        return {
            'repo_url': repo.html_url,
            'commit_sha': latest_commit_sha,
            'repo': repo
        }
        
    except Exception as e:
        print(f"GitHub Error: {e}")
        raise


def enable_github_pages(repo):
    """Enable GitHub Pages for the repository"""
    
    print("Enabling GitHub Pages...")
    
    try:
        url = f"https://api.github.com/repos/{GITHUB_USERNAME}/{repo.name}/pages"
        headers = {
            "Authorization": f"token {GITHUB_TOKEN}",
            "Accept": "application/vnd.github+json"
        }
        data = {
            "source": {
                "branch": "main",
                "path": "/"
            }
        }
        
        response = requests.post(url, json=data, headers=headers)
        
        if response.status_code in [201, 409]:
            print("GitHub Pages enabled")
            return True
        else:
            print(f"Pages response: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"Pages error (might already be enabled): {e}")
        return False


def update_existing_repo(repo_name, html_code, brief):
    """Update existing repository for Round 2"""
    
    print(f"Updating repository: {repo_name}")
    
    try:
        repo = github_client.get_repo(f"{GITHUB_USERNAME}/{repo_name}")

        contents = repo.get_contents("index.html")
        repo.update_file(
            "index.html",
            "Round 2: Update application based on new requirements",
            html_code,
            contents.sha
        )
        
        readme = repo.get_contents("README.md")
        current_readme = readme.decoded_content.decode('utf-8')
        updated_readme = current_readme + f"\n\n## Round 2 Update\n{brief}\n"
        
        repo.update_file(
            "README.md",
            "Round 2: Update README",
            updated_readme,
            readme.sha
        )
        
        print("Repository updated")
        
        commits = list(repo.get_commits())
        latest_commit_sha = commits[0].sha
        
        return {
            'repo_url': repo.html_url,
            'commit_sha': latest_commit_sha
        }
        
    except Exception as e:
        print(f"Update Error: {e}")
        raise


def send_to_evaluation(evaluation_url, data):
    """Send results to evaluation URL with exponential backoff retry"""
    
    max_retries = 5
    retry_delays = [1, 2, 4, 8, 16]
    
    for attempt in range(max_retries):
        try:
            print(f"Sending to evaluation URL (attempt {attempt + 1}/{max_retries})...")
            
            response = requests.post(
                evaluation_url,
                json=data,
                headers={'Content-Type': 'application/json'},
                timeout=30
            )
            
            if response.status_code == 200:
                print("Successfully sent to evaluation URL!")
                return True
            else:
                print(f"Evaluation returned status {response.status_code}")
                
        except Exception as e:
            print(f"Attempt {attempt + 1} failed: {e}")
        
        if attempt < max_retries - 1:
            delay = retry_delays[attempt]
            print(f"Retrying in {delay} seconds...")
            time.sleep(delay)
    
    print("Failed to send to evaluation URL after all retries")
    return False


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "message": "LLM Code Deployment API - Ready to receive requests",
        "student": AIPIPE_EMAIL,
        "endpoints": {
            "POST /api/build": "Main endpoint for receiving build requests"
        }
    }


@app.post("/api/build")
async def build_app(request: Request):
    """Main endpoint to receive build/update requests"""
    
    try:
        data = await request.json()
        

        email = data.get('email')
        secret = data.get('secret')
        task = data.get('task')
        round_num = data.get('round')
        nonce = data.get('nonce')
        brief = data.get('brief')
        checks = data.get('checks', [])
        evaluation_url = data.get('evaluation_url')
        attachments = data.get('attachments', [])
        
        print(f"\n{'='*60}")
        print(f"NEW REQUEST RECEIVED")
        print(f"{'='*60}")
        print(f"Task: {task}")
        print(f"Round: {round_num}")
        print(f"Email: {email}")
        print(f"{'='*60}\n")

        if secret != SECRET_KEY:
            print("Invalid secret!")
            raise HTTPException(status_code=401, detail="Invalid secret")
        
        print("Secret verified")

        print(f"Generating code for: {brief[:100]}...")
        html_code = generate_code_with_gemini(brief, checks, attachments)
        
        if round_num == 1:
            timestamp = int(time.time())
            repo_name = f"{task}-{timestamp}"
            
            repo_data = create_github_repo(repo_name, html_code, brief, data)
            enable_github_pages(repo_data['repo'])
            
        else: 
            user = github_client.get_user()
            repos = user.get_repos()
            
            repo_name = None
            for repo in repos:
                if repo.name.startswith(task):
                    repo_name = repo.name
                    break
            
            if not repo_name:
                print(f"Could not find repo for task: {task}")
                raise HTTPException(status_code=404, detail="Original repo not found")
            
            repo_data = update_existing_repo(repo_name, html_code, brief)
        
        print("Waiting 120 seconds for GitHub Pages to deploy...")
        time.sleep(120)

        pages_url = f"https://{GITHUB_USERNAME}.github.io/{repo_name}/"
        
        evaluation_data = {
            'email': email,
            'task': task,
            'round': round_num,
            'nonce': nonce,
            'repo_url': repo_data['repo_url'],
            'commit_sha': repo_data['commit_sha'],
            'pages_url': pages_url
        }
        
        print(f"\nRESULTS:")
        print(f"   Repo: {repo_data['repo_url']}")
        print(f"   Pages: {pages_url}")
        print(f"   Commit: {repo_data['commit_sha'][:7]}\n")
        send_to_evaluation(evaluation_url, evaluation_data)
        
        print(f"{'='*60}")
        print(f"REQUEST COMPLETED SUCCESSFULLY")
        print(f"{'='*60}\n")
        
        return JSONResponse(
            status_code=200,
            content={
                'status': 'success',
                'message': f'Round {round_num} completed successfully',
                'repo_url': repo_data['repo_url'],
                'pages_url': pages_url,
                'commit_sha': repo_data['commit_sha']
            }
        )
        
    except HTTPException as he:
        raise he
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)