import json
import datetime
import os
import logging
import re
from pathlib import Path

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('rule_updates.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def validate_customer_id(customer_id: str) -> bool:
    """
    Validate customer ID format:
    - Must be 32 characters
    - Must contain only hexadecimal characters (0-9, a-f)
    """
    customer_id = customer_id.strip()
    pattern = r'^[0-9a-f]{32}$'
    return bool(re.match(pattern, customer_id.lower()))

def get_customer_id() -> str:
    """
    Get and validate customer ID from user input.
    Converts uppercase to lowercase and validates format.
    """
    while True:
        customer_id = input("Enter new FALCON_CUSTOMER_ID: ").strip()
        
        if not customer_id:
            logger.warning("Customer ID cannot be empty. Please try again.")
            continue
            
        customer_id = customer_id.lower()
        
        if validate_customer_id(customer_id):
            logger.info(f"Valid customer ID format: {customer_id}")
            return customer_id
        else:
            logger.error("Invalid customer ID format. Must be 32 characters of hexadecimal (0-9, a-f)")
            logger.error("Example: eb752d71922a4d7fb9e93b9102854f7f")
            continue

def get_future_date(hours=24):
    """Get date 24 hours in the future in ISO format"""
    future_date = datetime.datetime.utcnow() + datetime.timedelta(hours=hours)
    return future_date.strftime('%Y-%m-%dT%H:%M:%SZ')

def clean_rule(rule: dict) -> dict:
    """Keep only required fields in the rule and set ID to empty"""
    required_fields = {
        'id': '',  # Always set to empty string regardless of existing value
        'name': rule.get('name', 'New Detection Rule'),
        'severity': rule.get('severity', 50),
        'customer_id': rule.get('customer_id', ''),
        'search': {
            'filter': rule.get('search', {}).get('filter', 'your-query-here'),
            'outcome': rule.get('search', {}).get('outcome', 'detection'),
            'lookback': rule.get('search', {}).get('lookback', '75m'),
            'trigger_mode': rule.get('search', {}).get('trigger_mode', 'summary')
        },
        'operation': {
            'schedule': {
                'definition': rule.get('operation', {}).get('schedule', {}).get('definition', '@every 1h')
            },
            'start_on': rule.get('operation', {}).get('start_on', get_future_date())
        },
        'status': rule.get('status', 'active')
    }
    return required_fields

def update_rules_file(input_file, new_customer_id):
    """Update rules file with new customer ID and future start date"""
    try:
        # Create backup
        backup_file = f"{input_file}.backup"
        logger.info(f"Creating backup of original rules file: {backup_file}")
        with open(input_file, 'r') as f:
            original_content = f.read()
            with open(backup_file, 'w') as bf:
                bf.write(original_content)
        
        logger.info(f"Reading rules from: {input_file}")
        with open(input_file, 'r') as f:
            rules = json.load(f)
        
        future_date = get_future_date()
        logger.info(f"Using future start date: {future_date}")
        
        modified_count = 0
        failed_rules = []
        total_rules = len(rules) if isinstance(rules, list) else 0
        
        logger.info(f"Processing {total_rules} rules...")
        
        if isinstance(rules, list):
            cleaned_rules = []
            for index, rule in enumerate(rules, 1):
                try:
                    rule_name = rule.get('name', f'Unknown Rule {index}')
                    logger.debug(f"Processing rule {index}/{total_rules}: {rule_name}")
                    
                    # Clean and update rule
                    cleaned_rule = clean_rule(rule)
                    cleaned_rule['customer_id'] = new_customer_id
                    cleaned_rule['operation']['start_on'] = future_date
                    
                    cleaned_rules.append(cleaned_rule)
                    modified_count += 1
                    
                    logger.debug(f"Updated rule '{rule_name}': "
                               f"customer_id: {new_customer_id}, "
                               f"start_on: {future_date}")
                    
                except Exception as e:
                    failed_rules.append(rule_name) # type: ignore
                    logger.error(f"Failed to update rule '{rule_name}': {str(e)}") # type: ignore
        
        # Write updated rules back to original file
        logger.info(f"Writing updated rules back to: {input_file}")
        with open(input_file, 'w') as f:
            json.dump(cleaned_rules, f, indent=2) # type: ignore
            
        # Summary report
        logger.info("\n=== Update Summary ===")
        logger.info(f"Total rules processed: {total_rules}")
        logger.info(f"Successfully modified: {modified_count}")
        logger.info(f"Failed updates: {len(failed_rules)}")
        
        if failed_rules:
            logger.warning("\nFailed rules:")
            for rule_name in failed_rules:
                logger.warning(f"- {rule_name}")
                
        return True
            
    except Exception as e:
        logger.error(f"Critical error processing rules file: {str(e)}", exc_info=True)
        # Restore backup if something went wrong
        if os.path.exists(backup_file): # type: ignore
            logger.info("Restoring from backup due to error")
            with open(backup_file, 'r') as bf: # type: ignore
                with open(input_file, 'w') as f:
                    f.write(bf.read())
        return False

def main():
    current_dir = Path(__file__).parent
    input_file = current_dir / "rules.json"
    
    logger.info("Starting rule update process")
    logger.info(f"Looking for rules file at: {input_file}")
    
    if not input_file.exists():
        logger.error(f"Input file not found: {input_file}")
        return
    
    customer_id = get_customer_id()
    logger.info(f"Using new customer ID: {customer_id}")
    
    if update_rules_file(input_file, customer_id):
        logger.info("Rule update process completed successfully")
    else:
        logger.error("Rule update process failed")

if __name__ == "__main__":
    main()
