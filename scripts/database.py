"""
Database module for Morning Brief system.
Handles SQLite operations for tracking email-to-reminder state.
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class Database:
    """Manages SQLite database operations for email and reminder tracking."""

    def __init__(self, db_path: str):
        """
        Initialize database connection.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self.initialize_db()

    @contextmanager
    def get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()

    def initialize_db(self):
        """Create database tables if they don't exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Main table for tracking emails and reminders
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS email_reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email_id TEXT UNIQUE NOT NULL,
                    subject TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    sender_email TEXT,
                    received_date TEXT NOT NULL,
                    body_preview TEXT,
                    reminder_id TEXT,
                    reminder_name TEXT,
                    priority TEXT NOT NULL,
                    action_description TEXT,
                    deadline TEXT,
                    status TEXT DEFAULT 'pending',
                    days_pending INTEGER DEFAULT 1,
                    created_date TEXT NOT NULL,
                    last_updated TEXT NOT NULL,
                    last_checked TEXT,
                    is_completed INTEGER DEFAULT 0,
                    notes TEXT
                )
            """)

            # Index for faster lookups
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_email_id
                ON email_reminders(email_id)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_status
                ON email_reminders(status)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_reminder_id
                ON email_reminders(reminder_id)
            """)

            logger.info("Database initialized successfully")

    def insert_email_reminder(self, email_data: Dict[str, Any],
                            analysis_data: Dict[str, Any],
                            reminder_id: Optional[str] = None,
                            reminder_name: Optional[str] = None) -> int:
        """
        Insert a new email-reminder record.

        Args:
            email_data: Email information from Mail.app
            analysis_data: LLM analysis results
            reminder_id: Apple Reminder ID
            reminder_name: Apple Reminder name/title

        Returns:
            ID of inserted record
        """
        now = datetime.now().isoformat()

        with self.get_connection() as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO email_reminders (
                    email_id, subject, sender, sender_email, received_date,
                    body_preview, reminder_id, reminder_name, priority,
                    action_description, deadline, status, days_pending,
                    created_date, last_updated
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                email_data['email_id'],
                email_data['subject'],
                email_data['sender'],
                email_data.get('sender_email', ''),
                email_data['received_date'],
                email_data.get('body_preview', '')[:500],
                reminder_id,
                reminder_name,
                analysis_data['priority'],
                analysis_data['action_description'],
                analysis_data.get('deadline'),
                'pending',
                1,
                now,
                now
            ))

            record_id = cursor.lastrowid
            logger.info(f"Inserted email reminder record: {record_id}")
            return record_id

    def get_email_by_id(self, email_id: str) -> Optional[Dict[str, Any]]:
        """
        Get email reminder record by email ID.

        Args:
            email_id: Email message ID

        Returns:
            Record dict or None if not found
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM email_reminders WHERE email_id = ?
            """, (email_id,))

            row = cursor.fetchone()
            if row:
                return dict(row)
            return None

    def get_pending_reminders(self) -> List[Dict[str, Any]]:
        """
        Get all pending (not completed) reminders.

        Returns:
            List of pending reminder records
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM email_reminders
                WHERE is_completed = 0 AND status = 'pending'
                ORDER BY priority, created_date
            """)

            return [dict(row) for row in cursor.fetchall()]

    def update_reminder_status(self, email_id: str, is_completed: bool,
                             days_pending: Optional[int] = None):
        """
        Update reminder completion status.

        Args:
            email_id: Email message ID
            is_completed: Whether reminder is completed
            days_pending: Number of days the item has been pending
        """
        now = datetime.now().isoformat()

        with self.get_connection() as conn:
            cursor = conn.cursor()

            if days_pending is not None:
                cursor.execute("""
                    UPDATE email_reminders
                    SET is_completed = ?, days_pending = ?,
                        last_updated = ?, last_checked = ?
                    WHERE email_id = ?
                """, (1 if is_completed else 0, days_pending, now, now, email_id))
            else:
                cursor.execute("""
                    UPDATE email_reminders
                    SET is_completed = ?, last_updated = ?, last_checked = ?
                    WHERE email_id = ?
                """, (1 if is_completed else 0, now, now, email_id))

            logger.info(f"Updated reminder status for email {email_id}: completed={is_completed}")

    def update_reminder_id(self, email_id: str, reminder_id: str,
                          reminder_name: str):
        """
        Update reminder ID for an email record.

        Args:
            email_id: Email message ID
            reminder_id: Apple Reminder ID
            reminder_name: Apple Reminder name
        """
        now = datetime.now().isoformat()

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE email_reminders
                SET reminder_id = ?, reminder_name = ?, last_updated = ?
                WHERE email_id = ?
            """, (reminder_id, reminder_name, now, email_id))

            logger.info(f"Updated reminder ID for email {email_id}")

    def increment_days_pending(self, email_id: str) -> int:
        """
        Increment the days_pending counter for an email.

        Args:
            email_id: Email message ID

        Returns:
            New days_pending value
        """
        now = datetime.now().isoformat()

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE email_reminders
                SET days_pending = days_pending + 1, last_updated = ?
                WHERE email_id = ?
            """, (now, email_id))

            cursor.execute("""
                SELECT days_pending FROM email_reminders WHERE email_id = ?
            """, (email_id,))

            row = cursor.fetchone()
            if row:
                days = row['days_pending']
                logger.info(f"Incremented days_pending for email {email_id} to {days}")
                return days
            return 1

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get database statistics.

        Returns:
            Dictionary with various statistics
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()

            stats = {}

            # Total emails tracked
            cursor.execute("SELECT COUNT(*) as count FROM email_reminders")
            stats['total_emails'] = cursor.fetchone()['count']

            # Pending reminders
            cursor.execute("""
                SELECT COUNT(*) as count FROM email_reminders
                WHERE is_completed = 0
            """)
            stats['pending_reminders'] = cursor.fetchone()['count']

            # Completed reminders
            cursor.execute("""
                SELECT COUNT(*) as count FROM email_reminders
                WHERE is_completed = 1
            """)
            stats['completed_reminders'] = cursor.fetchone()['count']

            # By priority
            cursor.execute("""
                SELECT priority, COUNT(*) as count
                FROM email_reminders
                WHERE is_completed = 0
                GROUP BY priority
            """)
            stats['by_priority'] = {row['priority']: row['count']
                                   for row in cursor.fetchall()}

            return stats

    def cleanup_old_completed(self, days: int = 30):
        """
        Remove completed reminders older than specified days.

        Args:
            days: Number of days to keep completed reminders
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM email_reminders
                WHERE is_completed = 1
                AND datetime(last_updated) < datetime('now', '-' || ? || ' days')
            """, (days,))

            deleted = cursor.rowcount
            if deleted > 0:
                logger.info(f"Cleaned up {deleted} old completed reminders")
