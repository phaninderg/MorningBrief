"""
Reminder manager module for Morning Brief system.
Manages Apple Reminders using AppleScript bridge.
"""

import json
import logging
import subprocess
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class ReminderManager:
    """Manages Apple Reminders using AppleScript."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize reminder manager.

        Args:
            config: Configuration dictionary
        """
        self.config = config
        self.reminders_config = config['reminders']
        self.applescript_dir = Path(config['applescript']['scripts_dir'])
        self.create_script = self.applescript_dir / 'create_reminder.applescript'
        self.update_script = self.applescript_dir / 'update_reminder.applescript'
        self.check_script = self.applescript_dir / 'check_reminder_status.applescript'

        self.list_name = self.reminders_config['list_name']
        self.priority_labels = self.reminders_config['priority_labels']

    def create_reminder(self, email: Dict[str, Any],
                       analysis: Dict[str, Any],
                       email_link: str,
                       days_pending: int = 1) -> Optional[Dict[str, Any]]:
        """
        Create a new reminder for an email action item.

        Args:
            email: Email dictionary
            analysis: LLM analysis results
            email_link: Message URL to link back to email
            days_pending: Number of days this item has been pending

        Returns:
            Dict with reminder_id and reminder_name, or None if failed
        """
        priority = analysis.get('priority', 'MEDIUM')
        priority_emoji = self.priority_labels.get(priority, priority)

        # Build reminder title
        if days_pending > 1:
            title = f"{priority_emoji} Day {days_pending} - {email.get('subject', 'No subject')}"
        else:
            title = f"{priority_emoji} - {email.get('subject', 'No subject')}"

        # Truncate title if too long
        if len(title) > 150:
            title = title[:147] + '...'

        # Build reminder notes
        notes = self._build_reminder_notes(email, analysis, email_link)

        logger.info(f"Creating reminder: {title[:50]}")

        try:
            # Call AppleScript
            result = subprocess.run(
                [
                    'osascript',
                    str(self.create_script),
                    self.list_name,
                    title,
                    notes,
                    'none'  # No due date for now
                ],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                logger.error(f"AppleScript error creating reminder: {result.stderr}")
                return None

            # Parse JSON response
            response = json.loads(result.stdout.strip())

            if 'error' in response:
                logger.error(f"Error creating reminder: {response['error']}")
                return None

            if response.get('success'):
                logger.info(f"Reminder created successfully: {response.get('reminder_name')}")
                return {
                    'reminder_id': response.get('reminder_id'),
                    'reminder_name': response.get('reminder_name')
                }
            else:
                logger.error("Failed to create reminder")
                return None

        except subprocess.TimeoutExpired:
            logger.error("Timeout while creating reminder")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AppleScript response: {e}")
            logger.debug(f"Raw output: {result.stdout}")
            return None
        except Exception as e:
            logger.error(f"Error creating reminder: {e}", exc_info=True)
            return None

    def update_reminder(self, reminder_id: str, email: Dict[str, Any],
                       analysis: Dict[str, Any], days_pending: int) -> bool:
        """
        Update an existing reminder with day counter.

        Args:
            reminder_id: Apple Reminder ID
            email: Email dictionary
            analysis: LLM analysis results
            days_pending: Number of days this item has been pending

        Returns:
            True if successful
        """
        priority = analysis.get('priority', 'MEDIUM')
        priority_emoji = self.priority_labels.get(priority, priority)

        # Build updated title with day counter
        title = f"{priority_emoji} Day {days_pending} - Still pending - {email.get('subject', 'No subject')}"

        # Truncate title if too long
        if len(title) > 150:
            title = title[:147] + '...'

        logger.info(f"Updating reminder to day {days_pending}: {reminder_id}")

        try:
            # Call AppleScript
            result = subprocess.run(
                [
                    'osascript',
                    str(self.update_script),
                    reminder_id,
                    title,
                    'keep'  # Keep existing notes
                ],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                logger.error(f"AppleScript error updating reminder: {result.stderr}")
                return False

            # Parse JSON response
            response = json.loads(result.stdout.strip())

            if 'error' in response:
                logger.error(f"Error updating reminder: {response['error']}")
                return False

            if response.get('success'):
                logger.info(f"Reminder updated successfully")
                return True
            else:
                logger.error("Failed to update reminder")
                return False

        except subprocess.TimeoutExpired:
            logger.error("Timeout while updating reminder")
            return False
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AppleScript response: {e}")
            logger.debug(f"Raw output: {result.stdout}")
            return False
        except Exception as e:
            logger.error(f"Error updating reminder: {e}", exc_info=True)
            return False

    def check_reminder_status(self, reminder_id: str) -> Optional[bool]:
        """
        Check if a reminder is completed.

        Args:
            reminder_id: Apple Reminder ID

        Returns:
            True if completed, False if not completed, None if error
        """
        try:
            # Call AppleScript
            result = subprocess.run(
                [
                    'osascript',
                    str(self.check_script),
                    reminder_id
                ],
                capture_output=True,
                text=True,
                timeout=30
            )

            if result.returncode != 0:
                logger.error(f"AppleScript error checking reminder: {result.stderr}")
                return None

            # Parse JSON response
            response = json.loads(result.stdout.strip())

            if 'error' in response:
                logger.debug(f"Error checking reminder: {response['error']}")
                return None

            if response.get('success'):
                return response.get('completed', False)
            else:
                return None

        except subprocess.TimeoutExpired:
            logger.error("Timeout while checking reminder status")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse AppleScript response: {e}")
            return None
        except Exception as e:
            logger.error(f"Error checking reminder status: {e}", exc_info=True)
            return None

    def _build_reminder_notes(self, email: Dict[str, Any],
                             analysis: Dict[str, Any],
                             email_link: str) -> str:
        """
        Build notes section for reminder.

        Args:
            email: Email dictionary
            analysis: LLM analysis results
            email_link: Message URL

        Returns:
            Formatted notes string
        """
        action = analysis.get('action_description', 'Take appropriate action')
        requester = analysis.get('requester', 'Unknown')
        deadline = analysis.get('deadline')
        sender = email.get('sender', 'Unknown')
        received_date = email.get('received_date', '')

        notes_parts = [
            f"ACTION: {action}",
            f"",
            f"FROM: {sender}",
            f"REQUESTED BY: {requester}",
        ]

        if deadline:
            notes_parts.append(f"DEADLINE: {deadline}")

        notes_parts.extend([
            f"RECEIVED: {received_date[:10]}",  # Just the date part
            f"",
            f"Open email: {email_link}"
        ])

        return '\n'.join(notes_parts)
