"""
Email fetcher module for Morning Brief system.
Fetches emails from Mac Mail app using AppleScript bridge.
"""

import json
import logging
import subprocess
from typing import List, Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class EmailFetcher:
    """Fetches emails from Mac Mail app using AppleScript."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize email fetcher.

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.email_config = config['email']
        self.applescript_dir = Path(config['applescript']['scripts_dir'])
        self.fetch_script = self.applescript_dir / 'fetch_emails.applescript'
        self.timeout = config['email'].get('fetch_timeout', 180)  # Default 3 minutes

    def fetch_emails(self) -> List[Dict[str, Any]]:
        """
        Fetch emails from Mail app.

        Returns:
            List of email dictionaries
        """
        logger.info("Fetching emails from Mail.app...")

        # Prepare arguments
        account_name = self.email_config['account_name']
        lookback_hours = self.email_config['lookback_hours']
        max_emails = self.email_config['max_emails']
        excluded_folders = ','.join(self.email_config['excluded_folders'])

        try:
            # Call AppleScript
            logger.debug(f"Calling AppleScript with timeout={self.timeout}s")
            result = subprocess.run(
                [
                    'osascript',
                    str(self.fetch_script),
                    account_name,
                    str(lookback_hours),
                    str(max_emails),
                    excluded_folders
                ],
                capture_output=True,
                text=True,
                timeout=self.timeout
            )

            if result.returncode != 0:
                logger.error(f"AppleScript error: {result.stderr}")
                return []

            # Parse JSON response
            response = json.loads(result.stdout.strip())

            if 'error' in response:
                logger.error(f"Error fetching emails: {response['error']}")
                return []

            if not response.get('success'):
                logger.error("Failed to fetch emails")
                return []

            emails = response.get('emails', [])
            count = response.get('count', 0)

            logger.info(f"Successfully fetched {count} emails")
            return emails

        except subprocess.TimeoutExpired:
            logger.error("Timeout while fetching emails")
            return []
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AppleScript response: {e}")
            logger.debug(f"Raw output: {result.stdout}")
            return []
        except Exception as e:
            logger.error(f"Error fetching emails: {e}", exc_info=True)
            return []

    def format_email_link(self, email_id: str) -> str:
        """
        Format email ID as a message:// URL for linking back to email.

        Args:
            email_id: Email message ID

        Returns:
            Formatted message URL
        """
        # Remove angle brackets if present
        clean_id = email_id.strip('<>')
        return f"message://%3C{clean_id}%3E"
