#!/usr/bin/env python3
"""
Morning Brief - Main orchestration script.
Scans emails, identifies action items, and creates Apple Reminders.
"""

import sys
import os
import logging
import argparse
from pathlib import Path
from datetime import datetime
import yaml

# Add scripts directory to path
sys.path.insert(0, str(Path(__file__).parent))

from database import Database
from email_fetcher import EmailFetcher
from llm_analyzer import LLMAnalyzer
from reminder_manager import ReminderManager


def setup_logging(config: dict) -> logging.Logger:
    """
    Set up logging configuration.

    Args:
        config: Configuration dictionary

    Returns:
        Configured logger
    """
    log_config = config['logging']
    log_dir = Path(log_config['log_dir'])
    log_dir.mkdir(parents=True, exist_ok=True)

    # Create log filename with date
    log_filename = datetime.now().strftime(log_config['log_file_pattern'])
    log_path = log_dir / log_filename

    # Configure logging
    log_level = getattr(logging, log_config['log_level'].upper())

    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_path),
            logging.StreamHandler(sys.stdout)
        ]
    )

    logger = logging.getLogger(__name__)
    logger.info("=" * 80)
    logger.info("Morning Brief - Starting new run")
    logger.info("=" * 80)

    return logger


def load_config(config_path: str) -> dict:
    """
    Load configuration from YAML file and resolve relative paths.

    Args:
        config_path: Path to config.yaml

    Returns:
        Configuration dictionary with absolute paths
    """
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # Get project root directory (parent of scripts directory)
    project_root = Path(__file__).parent.parent

    # Resolve relative paths to absolute paths
    if not Path(config['database']['path']).is_absolute():
        config['database']['path'] = str(project_root / config['database']['path'])

    if not Path(config['logging']['log_dir']).is_absolute():
        config['logging']['log_dir'] = str(project_root / config['logging']['log_dir'])

    if not Path(config['applescript']['scripts_dir']).is_absolute():
        config['applescript']['scripts_dir'] = str(project_root / config['applescript']['scripts_dir'])

    return config


def process_new_emails(config: dict, db: Database, email_fetcher: EmailFetcher,
                      llm_analyzer: LLMAnalyzer, reminder_mgr: ReminderManager,
                      logger: logging.Logger) -> int:
    """
    Process new emails and create reminders for action items.

    Args:
        config: Configuration dictionary
        db: Database instance
        email_fetcher: EmailFetcher instance
        llm_analyzer: LLMAnalyzer instance
        reminder_mgr: ReminderManager instance
        logger: Logger instance

    Returns:
        Number of new action items created
    """
    logger.info("Fetching new emails...")
    emails = email_fetcher.fetch_emails()

    if not emails:
        logger.info("No new emails found")
        return 0

    logger.info(f"Processing {len(emails)} emails...")

    new_action_items = 0

    for i, email in enumerate(emails, 1):
        email_id = email.get('email_id', '')
        subject = email.get('subject', 'No subject')

        logger.debug(f"[{i}/{len(emails)}] Processing: {subject[:50]}")

        # Check if we already processed this email
        existing = db.get_email_by_id(email_id)
        if existing:
            logger.debug(f"Email already processed, skipping: {email_id}")
            continue

        # Analyze with LLM
        analysis = llm_analyzer.analyze_email(email)

        if not analysis or not analysis.get('is_action_item'):
            logger.debug(f"Not an action item: {subject[:50]}")
            continue

        # Create reminder
        email_link = email_fetcher.format_email_link(email_id)
        reminder_result = reminder_mgr.create_reminder(email, analysis, email_link)

        if not reminder_result:
            logger.error(f"Failed to create reminder for: {subject[:50]}")
            continue

        # Store in database
        try:
            db.insert_email_reminder(
                email_data={
                    'email_id': email_id,
                    'subject': subject,
                    'sender': email.get('sender', ''),
                    'sender_email': email.get('sender_email', ''),
                    'received_date': email.get('received_date', ''),
                    'body_preview': email.get('body', '')[:500]
                },
                analysis_data=analysis,
                reminder_id=reminder_result['reminder_id'],
                reminder_name=reminder_result['reminder_name']
            )
            new_action_items += 1
            logger.info(f"Created action item: {subject[:50]} [Priority: {analysis.get('priority')}]")

        except Exception as e:
            logger.error(f"Failed to store email reminder in database: {e}", exc_info=True)

    return new_action_items


def update_existing_reminders(config: dict, db: Database,
                             reminder_mgr: ReminderManager,
                             logger: logging.Logger) -> tuple:
    """
    Check existing reminders and update status.

    Args:
        config: Configuration dictionary
        db: Database instance
        reminder_mgr: ReminderManager instance
        logger: Logger instance

    Returns:
        Tuple of (updated_count, completed_count)
    """
    logger.info("Checking existing reminders...")

    pending_reminders = db.get_pending_reminders()

    if not pending_reminders:
        logger.info("No pending reminders to check")
        return 0, 0

    logger.info(f"Checking {len(pending_reminders)} pending reminders...")

    updated_count = 0
    completed_count = 0

    for reminder in pending_reminders:
        email_id = reminder['email_id']
        reminder_id = reminder['reminder_id']
        subject = reminder['subject']

        if not reminder_id:
            logger.warning(f"No reminder ID for email: {email_id}")
            continue

        # Check reminder status
        is_completed = reminder_mgr.check_reminder_status(reminder_id)

        if is_completed is None:
            # Reminder not found (might have been deleted)
            logger.warning(f"Reminder not found: {reminder_id}")
            continue

        if is_completed:
            # Mark as completed in database
            db.update_reminder_status(email_id, is_completed=True)
            completed_count += 1
            logger.info(f"Reminder completed: {subject[:50]}")
        else:
            # Still pending - increment day counter if enabled
            if config['reminders'].get('day_counter_enabled', True):
                new_days = db.increment_days_pending(email_id)

                # Update reminder title with new day count
                analysis = {
                    'priority': reminder['priority'],
                    'action_description': reminder['action_description']
                }
                email = {
                    'subject': reminder['subject']
                }

                if reminder_mgr.update_reminder(reminder_id, email, analysis, new_days):
                    updated_count += 1
                    logger.info(f"Updated reminder to day {new_days}: {subject[:50]}")

    return updated_count, completed_count


def run_morning_brief(config_path: str, dry_run: bool = False):
    """
    Main function to run morning brief process.

    Args:
        config_path: Path to configuration file
        dry_run: If True, don't create/update reminders
    """
    # Load configuration
    config = load_config(config_path)

    # Setup logging
    logger = setup_logging(config)

    if dry_run:
        logger.info("DRY RUN MODE - No reminders will be created/updated")

    try:
        # Initialize components
        logger.info("Initializing components...")

        db = Database(config['database']['path'])
        email_fetcher = EmailFetcher(config)
        llm_analyzer = LLMAnalyzer(config)
        reminder_mgr = ReminderManager(config)

        # Test Ollama connection
        logger.info("Testing Ollama connection...")
        if not llm_analyzer.test_connection():
            logger.error("Failed to connect to Ollama. Please ensure Ollama is running and the model is available.")
            sys.exit(1)

        logger.info("All components initialized successfully")

        # Process new emails
        if not dry_run:
            new_items = process_new_emails(
                config, db, email_fetcher, llm_analyzer, reminder_mgr, logger
            )
        else:
            emails = email_fetcher.fetch_emails()
            logger.info(f"[DRY RUN] Would process {len(emails)} emails")
            new_items = 0

        # Update existing reminders
        if not dry_run:
            updated, completed = update_existing_reminders(
                config, db, reminder_mgr, logger
            )
        else:
            updated = 0
            completed = 0

        # Get statistics
        stats = db.get_statistics()

        # Summary
        logger.info("=" * 80)
        logger.info("Morning Brief - Summary")
        logger.info("=" * 80)
        logger.info(f"New action items created: {new_items}")
        logger.info(f"Existing reminders updated: {updated}")
        logger.info(f"Reminders completed: {completed}")
        logger.info(f"Total pending reminders: {stats.get('pending_reminders', 0)}")
        logger.info(f"Total completed reminders: {stats.get('completed_reminders', 0)}")

        if stats.get('by_priority'):
            logger.info("\nPending reminders by priority:")
            for priority, count in sorted(stats['by_priority'].items()):
                logger.info(f"  {priority}: {count}")

        logger.info("=" * 80)
        logger.info("Morning Brief completed successfully")
        logger.info("=" * 80)

        # Cleanup old completed items (keep last 30 days)
        db.cleanup_old_completed(30)

    except Exception as e:
        logger.error(f"Fatal error in morning brief: {e}", exc_info=True)
        sys.exit(1)


def main():
    """Main entry point."""
    # Get default config path relative to project root
    default_config = str(Path(__file__).parent.parent / 'config.yaml')

    parser = argparse.ArgumentParser(
        description='Morning Brief - Email action item scanner and reminder creator'
    )
    parser.add_argument(
        '--config',
        default=default_config,
        help='Path to configuration file'
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Run in dry-run mode (no reminders created)'
    )

    args = parser.parse_args()

    run_morning_brief(args.config, args.dry_run)


if __name__ == '__main__':
    main()
