import os
import sys
import yaml
import json
import time
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional
import argparse

# MANUAL ENVIRONMENT SETUP - BYPASSING .ENV FILE ISSUES
# ======================================================

# First, check if GROQ_KEY is in environment (from 'set' command)
groq_key = os.environ.get("GROQ_KEY")

if not groq_key:
    # Try to read from .env file if it exists, with error handling
    try:
        if os.path.exists(".env"):
            with open(".env", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("GROQ_KEY="):
                        groq_key = line.strip().split("=", 1)[1]
                        os.environ["GROQ_KEY"] = groq_key
                        break
    except Exception as e:
        print(f"⚠️ Warning: Could not read .env file: {e}")

if not groq_key:
    print("❌ GROQ_KEY not found in environment or .env file")
    print("Please run: set GROQ_KEY=your_api_key_here")
    print("Or create a .env file with: GROQ_KEY=your_api_key_here")
    sys.exit(1)

print("✅ GROQ_KEY found")

# Now import the rest of the libraries
from groq import Groq
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
import questionary
from jinja2 import Template

# Initialize rich console
console = Console()

# Initialize Groq client
client = Groq(api_key=groq_key)

class B2BLeadFactory:
    def __init__(self, config_path: str = "b2b_lead_factory.yaml"):
        self.config_path = config_path
        self.config = self._load_config()
        self.factory = self.config["factory"]
        self.modules = self.config["modules"]
        self.base_dir = None
        self.user_data = {}
        
    def _load_config(self) -> Dict:
        """Load YAML configuration with fallback to default"""
        try:
            # Try to load specialized B2B config first
            if os.path.exists("b2b_lead_factory.yaml"):
                with open("b2b_lead_factory.yaml", "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
                    console.print("✅ [green]Loaded B2B Lead Factory configuration[/green]")
                    return config
            # Fall back to original config
            elif os.path.exists("child_factory.yaml"):
                with open("child_factory.yaml", "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)
                    console.print("⚠️ [yellow]Using standard configuration (B2B config not found)[/yellow]")
                    return config
            else:
                console.print("[bold red]❌ No configuration file found[/bold red]")
                sys.exit(1)
        except Exception as e:
            console.print(f"[bold red]❌ YAML load error: {e}[/bold red]")
            sys.exit(1)
    
    def _setup_output_directory(self) -> str:
        """Create timestamped output directory"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Get user's business name for personalization
        business_name = self.user_data.get('business_name', '').lower().replace(' ', '_')
        if business_name:
            base_dir = f"products/b2b_leads/{business_name}_{timestamp}"
        else:
            base_dir = f"products/b2b_leads/{timestamp}"
            
        os.makedirs(base_dir, exist_ok=True)
        return base_dir
    
    def _collect_user_input(self):
        """Interactive user input collection with rich prompts"""
        console.print(Panel.fit(
            "[bold cyan]🚀 B2B Lead Generator Setup[/bold cyan]\n"
            "Let's configure your lead generation system",
            border_style="cyan"
        ))
        
        # Business Information
        self.user_data['business_name'] = questionary.text(
            "What's your business/startup name?",
            default="My SaaS"
        ).ask()
        
        self.user_data['niche'] = questionary.text(
            "Describe your B2B product/service in detail:",
            instruction="Example: 'AI-powered email marketing for Shopify stores' or 'DevOps monitoring tool for startups'",
            validate=lambda text: len(text) > 10 or "Please be more specific"
        ).ask()
        
        self.user_data['target_audience'] = questionary.select(
            "Who is your ideal customer?",
            choices=[
                "SaaS Founders",
                "Marketing Agencies",
                "Tech Startups",
                "E-commerce Businesses",
                "B2B Service Providers",
                "Enterprise Companies",
                "Developers/Engineers",
                "Other"
            ]
        ).ask()
        
        if self.user_data['target_audience'] == "Other":
            self.user_data['target_audience'] = questionary.text("Enter your target audience:").ask()
        
        self.user_data['customer_job_titles'] = questionary.text(
            "What job titles do your customers have? (comma separated)",
            default="Founder, CEO, CTO, Marketing Manager, Product Manager"
        ).ask()
        
        self.user_data['pain_points'] = questionary.text(
            "What are your customers' main pain points? (comma separated)",
            instruction="Example: 'high churn, low conversion, technical debt'"
        ).ask()
        
        # Business Stage
        self.user_data['business_stage'] = questionary.select(
            "What stage is your business in?",
            choices=[
                "Pre-launch / Idea stage",
                "Just launched (0-10 customers)",
                "Growing (11-100 customers)",
                "Scaling (100+ customers)"
            ]
        ).ask()
        
        # Lead Generation Goals
        self.user_data['weekly_lead_goal'] = questionary.text(
            "How many leads do you want per week?",
            default="10"
        ).ask()
        
        # Additional context
        self.user_data['competitors'] = questionary.text(
            "Who are your main competitors? (comma separated, optional)"
        ).ask()
        
        # Remove quotes if user added them
        for key in ['niche', 'pain_points', 'customer_job_titles']:
            if self.user_data.get(key):
                self.user_data[key] = self.user_data[key].strip("'\"")
        
        console.print("\n[green]✅ Setup complete! Generating your custom lead system...[/green]\n")
        
    def build_prompt(self, module: Dict, user_input: Dict) -> str:
        """Enhanced prompt builder with B2B context"""
        
        # Format output structure
        output_items = []
        for item in module["output"]:
            for key, value in item.items():
                formatted_key = key.replace('_', ' ').title()
                output_items.append(f"### {formatted_key}\n{value}")
        
        outputs = "\n\n".join(output_items)
        
        # Build comprehensive context
        context = f"""
BUSINESS CONTEXT:
- Business: {user_input.get('business_name', 'My SaaS')}
- Niche: {user_input.get('niche', 'B2B SaaS')}
- Target Audience: {user_input.get('target_audience', 'B2B decision makers')}
- Customer Job Titles: {user_input.get('customer_job_titles', 'Founders, Managers')}
- Pain Points: {user_input.get('pain_points', 'Efficiency, growth, cost reduction')}
- Business Stage: {user_input.get('business_stage', 'Growing')}
- Weekly Lead Goal: {user_input.get('weekly_lead_goal', '10')} leads/week
- Competitors: {user_input.get('competitors', 'Not specified')}
"""

        prompt = f"""
You are a B2B lead generation expert specializing in Reddit. Your task is to create a highly actionable, 
data-driven lead generation system for a B2B business.

{context}

MODULE PURPOSE:
{module['purpose']}

{module.get('user_prompt', '')}

Generate detailed, specific content for each section below. Focus on:
- ACTIONABLE insights they can use TODAY
- SPECIFIC examples related to their niche
- REALISTIC scenarios and responses
- DATA-DRIVEN recommendations

{outputs}

FORMATTING REQUIREMENTS:
- Use clear markdown headings
- Include bullet points for lists
- Add tables where appropriate
- Provide code blocks for templates
- Include [bracketed] placeholders for personalization

TONE:
- Practical and no-fluff
- Authoritative but helpful
- Business-focused
- Results-oriented
"""
        return prompt
    
    def generate_content(self, prompt: str, module_name: str) -> str:
        """Generate content with progress indication and retry logic"""
        
        max_retries = 3
        retry_delay = 2
        
        for attempt in range(max_retries):
            try:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    transient=True,
                ) as progress:
                    progress.add_task(description=f"🤖 AI generating {module_name}...", total=None)
                    
                    response = client.chat.completions.create(
                        model="llama-3.3-70b-versatile",
                        messages=[
                            {"role": "system", "content": "You are a B2B lead generation expert. Output only the structured analysis with clear markdown formatting. Be specific and actionable."},
                            {"role": "user", "content": prompt}
                        ],
                        temperature=0.7,
                        max_tokens=3000,
                        top_p=0.9
                    )
                    
                    return response.choices[0].message.content
                    
            except Exception as e:
                if attempt < max_retries - 1:
                    console.print(f"  ⚠️  Attempt {attempt + 1} failed, retrying... ({e})")
                    time.sleep(retry_delay)
                else:
                    console.print(f"  ❌ Failed to generate after {max_retries} attempts: {e}")
                    return f"# Error Generating Content\n\nFailed to generate content for {module_name}.\nError: {str(e)}"
    
    def _markdown_to_html(self, markdown_text: str) -> str:
        """
        Convert markdown to HTML without external dependencies
        Handles basic markdown syntax commonly used in the output
        """
        html = markdown_text
        
        # Code blocks (must be handled first)
        def replace_code_block(match):
            code = match.group(1)
            return f'<pre><code>{code}</code></pre>'
        
        # Match ```code``` blocks
        pattern = r'```(.*?)```'
        html = re.sub(pattern, replace_code_block, html, flags=re.DOTALL)
        
        # Inline code
        html = re.sub(r'`(.*?)`', r'<code>\1</code>', html)
        
        # Headers
        html = re.sub(r'^### (.*?)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
        html = re.sub(r'^## (.*?)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
        html = re.sub(r'^# (.*?)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
        
        # Bold
        html = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', html)
        html = re.sub(r'__(.*?)__', r'<strong>\1</strong>', html)
        
        # Italic
        html = re.sub(r'\*(.*?)\*', r'<em>\1</em>', html)
        html = re.sub(r'_(.*?)_', r'<em>\1</em>', html)
        
        # Lists
        lines = html.split('\n')
        in_list = False
        result_lines = []
        
        for line in lines:
            # Unordered list
            match = re.match(r'^\s*[\*\-]\s+(.*)$', line)
            if match:
                if not in_list:
                    in_list = True
                    result_lines.append('<ul>')
                result_lines.append(f'<li>{match.group(1)}</li>')
            else:
                if in_list:
                    result_lines.append('</ul>')
                    in_list = False
                result_lines.append(line)
        
        if in_list:
            result_lines.append('</ul>')
        
        html = '\n'.join(result_lines)
        
        # Paragraphs
        lines = html.split('\n')
        result_lines = []
        
        for line in lines:
            line = line.strip()
            if line and not line.startswith('<') and not line.endswith('>') and not line.startswith('</'):
                if not re.match(r'^<[^>]+>', line) and not re.match(r'.*</[^>]+>$', line):
                    result_lines.append(f'<p>{line}</p>')
                else:
                    result_lines.append(line)
            else:
                result_lines.append(line)
        
        html = '\n'.join(result_lines)
        
        return html
    
    def generate_html_report(self) -> str:
        """Generate a beautiful HTML report for the lead system"""
        
        html_template = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ business_name }} - B2B Lead System</title>
    <style>
        :root {
            --primary: #2563eb;
            --secondary: #7c3aed;
            --success: #10b981;
            --warning: #f59e0b;
            --danger: #ef4444;
            --dark: #1f2937;
            --light: #f3f4f6;
        }
        
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            line-height: 1.6;
            color: var(--dark);
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 2rem;
        }
        
        .container {
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, var(--primary), var(--secondary));
            color: white;
            padding: 3rem;
            text-align: center;
        }
        
        .header h1 {
            font-size: 2.5rem;
            margin-bottom: 1rem;
        }
        
        .header .badge {
            background: rgba(255,255,255,0.2);
            padding: 0.5rem 1rem;
            border-radius: 50px;
            display: inline-block;
            font-size: 0.9rem;
        }
        
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 1.5rem;
            padding: 2rem;
            background: var(--light);
        }
        
        .stat-card {
            background: white;
            padding: 1.5rem;
            border-radius: 12px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
            text-align: center;
        }
        
        .stat-card .value {
            font-size: 2rem;
            font-weight: bold;
            color: var(--primary);
        }
        
        .stat-card .label {
            color: #666;
            margin-top: 0.5rem;
        }
        
        .modules {
            padding: 2rem;
        }
        
        .module {
            background: white;
            border: 1px solid #e5e7eb;
            border-radius: 12px;
            margin-bottom: 2rem;
            overflow: hidden;
        }
        
        .module-header {
            background: linear-gradient(135deg, #f8f9fa, #e9ecef);
            padding: 1.5rem;
            border-bottom: 1px solid #dee2e6;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }
        
        .module-header h2 {
            font-size: 1.5rem;
            color: var(--dark);
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }
        
        .module-content {
            padding: 2rem;
            display: none;
        }
        
        .module-content.active {
            display: block;
        }
        
        .toggle-btn {
            background: var(--primary);
            color: white;
            border: none;
            padding: 0.5rem 1rem;
            border-radius: 6px;
            cursor: pointer;
            font-size: 0.9rem;
        }
        
        .markdown-body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
            line-height: 1.6;
        }
        
        .markdown-body h1 { 
            font-size: 2em; 
            margin: 0.67em 0;
            color: var(--primary);
        }
        .markdown-body h2 { 
            font-size: 1.5em; 
            margin: 0.75em 0;
            color: var(--secondary);
        }
        .markdown-body h3 { 
            font-size: 1.25em; 
            margin: 1em 0;
            color: var(--dark);
        }
        .markdown-body ul, .markdown-body ol { 
            padding-left: 2em; 
            margin: 1em 0; 
        }
        .markdown-body li {
            margin: 0.5em 0;
        }
        .markdown-body code { 
            background: #f1f5f9; 
            padding: 0.2em 0.4em; 
            border-radius: 3px;
            font-family: 'Courier New', monospace;
            font-size: 0.9em;
            color: var(--danger);
        }
        .markdown-body pre {
            background: #1e293b;
            color: #e2e8f0;
            padding: 1rem;
            border-radius: 8px;
            overflow-x: auto;
            margin: 1em 0;
        }
        .markdown-body pre code {
            background: transparent;
            color: #e2e8f0;
            padding: 0;
        }
        
        .footer {
            background: var(--light);
            padding: 2rem;
            text-align: center;
            color: #666;
            border-top: 1px solid #dee2e6;
        }
        
        .print-btn {
            background: var(--success);
            color: white;
            border: none;
            padding: 0.75rem 1.5rem;
            border-radius: 8px;
            font-size: 1rem;
            cursor: pointer;
            margin-top: 1rem;
            transition: transform 0.2s;
        }
        
        .print-btn:hover {
            transform: translateY(-2px);
        }
        
        @media print {
            body { background: white; padding: 0; }
            .container { box-shadow: none; }
            .toggle-btn { display: none; }
            .module-content { display: block !important; }
            .print-btn { display: none; }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🚀 {{ business_name }}</h1>
            <p class="badge">B2B Lead Generation System</p>
            <p>Generated on {{ generation_date }}</p>
        </div>
        
        <div class="stats-grid">
            <div class="stat-card">
                <div class="value">{{ weekly_lead_goal }}</div>
                <div class="label">Weekly Lead Goal</div>
            </div>
            <div class="stat-card">
                <div class="value">{{ modules_count }}</div>
                <div class="label">Modules Generated</div>
            </div>
            <div class="stat-card">
                <div class="value">{{ target_audience }}</div>
                <div class="label">Target Audience</div>
            </div>
        </div>
        
        <div class="modules">
            {% for module in modules %}
            <div class="module">
                <div class="module-header" onclick="toggleModule(this)">
                    <h2>{{ module.icon }} {{ module.display_name }}</h2>
                    <button class="toggle-btn">▼</button>
                </div>
                <div class="module-content">
                    <div class="markdown-body">
                        {{ module.content|safe }}
                    </div>
                </div>
            </div>
            {% endfor %}
        </div>
        
        <div class="footer">
            <button class="print-btn" onclick="window.print()">🖨️ Print / Save PDF</button>
            <p style="margin-top: 1rem;">Generated with B2B Lead Factory • Start finding your ideal customers today</p>
        </div>
    </div>
    
    <script>
        function toggleModule(header) {
            const content = header.nextElementSibling;
            const btn = header.querySelector('.toggle-btn');
            
            content.classList.toggle('active');
            btn.textContent = content.classList.contains('active') ? '▲' : '▼';
        }
        
        // Open first module by default
        document.addEventListener('DOMContentLoaded', function() {
            const firstModule = document.querySelector('.module-content');
            if (firstModule) {
                firstModule.classList.add('active');
                const firstBtn = document.querySelector('.toggle-btn');
                if (firstBtn) firstBtn.textContent = '▲';
            }
        });
    </script>
</body>
</html>
        """
        
        template = Template(html_template)
        
        # Convert markdown content to HTML using our built-in converter
        modules_html = []
        for module in self.modules:
            module_file = Path(self.base_dir) / "analysis_engine" / f"{module['name']}.md"
            if module_file.exists():
                with open(module_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # Convert markdown to HTML using our custom function
                    html_content = self._markdown_to_html(content)
                    modules_html.append({
                        'icon': module.get('icon', '📄'),
                        'display_name': module['display_name'],
                        'content': html_content
                    })
        
        html_output = template.render(
            business_name=self.user_data.get('business_name', 'My Business'),
            generation_date=datetime.now().strftime('%B %d, %Y at %I:%M %p'),
            weekly_lead_goal=self.user_data.get('weekly_lead_goal', '10'),
            target_audience=self.user_data.get('target_audience', 'B2B Decision Makers'),
            modules_count=len(modules_html),
            modules=modules_html
        )
        
        return html_output
    
    def run(self):
        """Main execution flow"""
        
        # Display banner
        console.print(Panel.fit(
            "[bold cyan]╔════════════════════════════════════════╗\n"
            "║     B2B LEAD GENERATION FACTORY v2.0    ║\n"
            "║    Turn Reddit Discussions Into Deals    ║\n"
            "╚════════════════════════════════════════╝[/bold cyan]",
            border_style="cyan"
        ))
        
        # Collect user input
        self._collect_user_input()
        
        # Setup output directory
        self.base_dir = self._setup_output_directory()
        
        console.print(f"📁 [dim]Output directory: {self.base_dir}[/dim]")
        
        # Save user data
        with open(f"{self.base_dir}/user_profile.json", "w", encoding="utf-8") as f:
            json.dump(self.user_data, f, indent=2, ensure_ascii=False)
        
        # Generate modules with progress
        console.print("\n[bold cyan]🔨 Generating Your Lead Generation System[/bold cyan]")
        
        module_results = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            console=console
        ) as progress:
            
            task = progress.add_task(
                description="Processing modules...",
                total=len(self.modules)
            )
            
            for module in self.modules:
                progress.update(task, description=f"📝 {module['display_name']}")
                
                prompt = self.build_prompt(module, self.user_data)
                result = self.generate_content(prompt, module['name'])
                
                folder = f"{self.base_dir}/analysis_engine"
                os.makedirs(folder, exist_ok=True)
                
                file_path = f"{folder}/{module['name']}.md"
                with open(file_path, "w", encoding="utf-8") as f:
                    f.write(result)
                
                module_results.append({
                    'name': module['name'],
                    'display_name': module['display_name'],
                    'file': file_path
                })
                
                progress.update(task, advance=1)
        
        # Generate summary
        summary = f"""# {self.user_data.get('business_name')} - B2B Lead Generation System

## Business Profile
- **Niche:** {self.user_data.get('niche')}
- **Target Audience:** {self.user_data.get('target_audience')}
- **Customer Titles:** {self.user_data.get('customer_job_titles')}
- **Pain Points:** {self.user_data.get('pain_points')}
- **Business Stage:** {self.user_data.get('business_stage')}
- **Weekly Lead Goal:** {self.user_data.get('weekly_lead_goal')}
- **Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Modules Generated
"""
        for module in module_results:
            summary += f"- [{module['display_name']}](analysis_engine/{module['name']}.md)\n"
        
        with open(f"{self.base_dir}/README.md", "w", encoding="utf-8") as f:
            f.write(summary)
        
        # Generate HTML report
        console.print("\n[bold cyan]📊 Generating HTML Report...[/bold cyan]")
        html_content = self.generate_html_report()
        with open(f"{self.base_dir}/report.html", "w", encoding="utf-8") as f:
            f.write(html_content)
        
        # Final success message
        console.print("\n[bold green]✅ SUCCESS! Your B2B Lead System is Ready![/bold green]")
        
        # Display results table
        table = Table(title="Generated Modules", border_style="green")
        table.add_column("Module", style="cyan")
        table.add_column("File", style="green")
        table.add_column("Status", style="yellow")
        
        for module in module_results:
            table.add_row(
                module['display_name'],
                module['name'] + '.md',
                "✅ Generated"
            )
        
        console.print(table)
        
        # Next steps panel
        console.print(Panel(
            f"[bold cyan]📂 Output Directory:[/bold cyan] {self.base_dir}\n\n"
            "[bold green]Next Steps:[/bold green]\n"
            "1️⃣ Open the HTML report for an interactive view\n"
            "2️⃣ Start with the Keyword Analyzer to find your best terms\n"
            "3️⃣ Monitor suggested subreddits daily\n"
            "4️⃣ Use response templates to engage leads\n"
            "5️⃣ Track your progress and refine\n\n"
            "[dim]💡 Pro tip: Bookmark the HTML report for daily reference[/dim]",
            title="🚀 Ready to Generate Leads!",
            border_style="green"
        ))

def create_b2b_config():
    """Create B2B-focused config from original"""
    if os.path.exists("child_factory.yaml"):
        with open("child_factory.yaml", "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        
        # Modify config for B2B focus
        config['factory']['product_name'] = "B2B SaaS Lead Generator – Find High-Value Clients on Reddit"
        config['factory']['tagline'] = "Turn Reddit discussions into qualified B2B leads and partnerships"
        config['factory']['description'] = "An AI tool that scans Reddit to find businesses and professionals actively seeking your B2B solution"
        
        with open("b2b_lead_factory.yaml", "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, sort_keys=False)
        
        return True
    return False

def main():
    parser = argparse.ArgumentParser(description='B2B Lead Generation Factory')
    parser.add_argument('--config', type=str, default='b2b_lead_factory.yaml',
                       help='Path to configuration YAML file')
    parser.add_argument('--quick', action='store_true',
                       help='Quick mode - skip interactive prompts')
    parser.add_argument('--create-config', action='store_true',
                       help='Create B2B config from original and exit')
    
    args = parser.parse_args()
    
    if args.create_config:
        if create_b2b_config():
            console.print("[green]✅ Created b2b_lead_factory.yaml successfully[/green]")
        else:
            console.print("[red]❌ Could not create config - child_factory.yaml not found[/red]")
        sys.exit(0)
    
    # Check if config exists, if not create from original
    if not os.path.exists(args.config) and args.config == 'b2b_lead_factory.yaml':
        console.print("[yellow]⚠️  B2B config not found. Would you like to create it from child_factory.yaml?[/yellow]")
        if Confirm.ask("Create B2B configuration?"):
            if create_b2b_config():
                console.print("[green]✅ Created b2b_lead_factory.yaml[/green]")
            else:
                console.print("[red]❌ child_factory.yaml not found[/red]")
                sys.exit(1)
        else:
            console.print("[red]❌ Cannot continue without configuration[/red]")
            sys.exit(1)
    
    # Run the factory
    factory = B2BLeadFactory(args.config)
    
    if args.quick:
        # Quick mode with defaults
        factory.user_data = {
            'business_name': 'My SaaS',
            'niche': 'B2B SaaS',
            'target_audience': 'SaaS Founders',
            'customer_job_titles': 'Founder, CTO, Product Manager',
            'pain_points': 'Customer acquisition, retention, growth',
            'business_stage': 'Growing',
            'weekly_lead_goal': '10',
            'competitors': ''
        }
        factory.base_dir = factory._setup_output_directory()
        console.print("[yellow]⚡ Quick mode enabled - using default values[/yellow]")
        
        # Generate modules
        console.print("\n[bold cyan]🔨 Generating Your Lead System...[/bold cyan]")
        
        module_results = []
        for module in factory.modules:
            console.print(f"  📝 Generating {module['display_name']}...")
            prompt = factory.build_prompt(module, factory.user_data)
            result = factory.generate_content(prompt, module['name'])
            
            folder = f"{factory.base_dir}/analysis_engine"
            os.makedirs(folder, exist_ok=True)
            
            file_path = f"{folder}/{module['name']}.md"
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(result)
            
            module_results.append(module['display_name'])
        
        # Generate HTML report
        console.print("\n[bold cyan]📊 Generating HTML Report...[/bold cyan]")
        html_content = factory.generate_html_report()
        with open(f"{factory.base_dir}/report.html", "w", encoding="utf-8") as f:
            f.write(html_content)
        
        console.print(f"\n[bold green]✅ Lead system generated in: {factory.base_dir}[/bold green]")
        console.print(f"📊 Open [cyan]{factory.base_dir}/report.html[/cyan] in your browser")
    else:
        factory.run()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        console.print("\n[yellow]⚠️  Process interrupted by user[/yellow]")
        sys.exit(0)
    except Exception as e:
        console.print(f"\n[bold red]❌ Unexpected error: {e}[/bold red]")
        import traceback
        console.print(traceback.format_exc())
        sys.exit(1)