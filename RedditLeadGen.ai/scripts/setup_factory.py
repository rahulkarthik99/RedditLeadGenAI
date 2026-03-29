#!/usr/bin/env python3
"""Script to run the factory for a user"""

import os
import sys
import json
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from scripts.produce import B2BLeadFactory

def generate_leads_for_user(user_data, user_id):
    """Generate leads for a specific user"""
    
    # Initialize factory with config from config folder
    factory = B2BLeadFactory(config_path="config/b2b_lead_factory.yaml")
    
    # Set user data
    factory.user_data = user_data
    
    # Setup output directory in products folder
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    business_name = user_data.get('business_name', '').lower().replace(' ', '_')
    factory.base_dir = f"products/b2b_leads/{business_name}_{timestamp}"
    os.makedirs(factory.base_dir, exist_ok=True)
    
    # Generate modules
    module_results = []
    for module in factory.modules:
        prompt = factory.build_prompt(module, factory.user_data)
        result = factory.generate_content(prompt, module['name'])
        
        folder = f"{factory.base_dir}/analysis_engine"
        os.makedirs(folder, exist_ok=True)
        
        file_path = f"{folder}/{module['name']}.md"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(result)
        
        module_results.append(module['name'])
    
    # Generate HTML report
    html_content = factory.generate_html_report()
    with open(f"{factory.base_dir}/report.html", "w", encoding="utf-8") as f:
        f.write(html_content)
    
    return factory.base_dir

if __name__ == "__main__":
    # Example usage
    test_user = {
        'business_name': 'Test SaaS',
        'niche': 'AI-powered email marketing for Shopify',
        'target_audience': 'E-commerce owners',
        'customer_job_titles': 'Owner, Marketing Manager',
        'pain_points': 'Low email open rates, poor conversion',
        'business_stage': 'Growing',
        'weekly_lead_goal': '20',
        'competitors': 'Klaviyo, Mailchimp'
    }
    
    output_dir = generate_leads_for_user(test_user, 1)
    print(f"✅ Leads generated in: {output_dir}")