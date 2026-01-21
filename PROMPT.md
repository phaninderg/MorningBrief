I need you to build a "Morning Brief" system that scans my Mac Mail app for action items and creates Apple Reminders. Here are the requirements:

CONTEXT:
- I use Mac Mail connected to Exchange
- Account name in Mail.app is "Exchange" 
- I have Ollama installed with llama3.1:8b model
- I want this to run automatically at 10:00 AM IST every day
- I'm admin on my Mac, running macOS

REQUIREMENTS:

1. PROJECT STRUCTURE:
Create in current directory
- Python scripts for email scanning and LLM analysis
- AppleScripts for Mail.app and Reminders.app integration
- SQLite database to track email→reminder state
- config.yaml for all settings
- setup.sh for automated installation
- requirements.txt for dependencies

2. FUNCTIONALITY:
- Scan last 48 hours of emails from ALL folders EXCEPT: Sent Messages, Deleted Items, Junk, Spam, Trash
- Process max 50 emails per run
- Use Ollama (llama3.1:8b) to analyze each email and determine:
  * Is it an action item? (approval, training, sign-off, meeting, etc.)
  * Priority level: URGENT, HIGH, MEDIUM, LOW
  * Extract: what needs to be done, who requested it, deadline if mentioned
- Create individual Apple Reminders in list "Work Action Items"
- Group reminders by priority with emojis: 🔴 URGENT, 🟠 HIGH, 🟡 MEDIUM, 🟢 LOW

3. STATE TRACKING (SQLite):
- Track: email_id, subject, sender, reminder_id, priority, status, created_date, last_updated
- On subsequent runs:
  * Check which reminders are still incomplete
  * If email still needs action: update existing reminder with "🔴 Day 2 - Still pending"
  * Don't create duplicates for same email
  * Add new action items found in latest scan

4. SCHEDULING:
- Create launchd plist to run automatically at 10:00 AM IST daily
- Log output to MorningBrief/logs/

5. APPLE SCRIPT BRIDGES:
- fetch_emails.applescript: Get emails from Mail.app with subject, sender, date, body, message ID
- create_reminder.applescript: Create reminder in "Work Action Items" list with notes including email link
- update_reminder.applescript: Update existing reminder text
- check_reminder_status.applescript: Check if reminder is completed

6. SETUP SCRIPT (setup.sh):
Should:
- Check Python 3.x and pip
- Create virtual environment
- Install dependencies
- Test Ollama connection
- Request Mail.app and Reminders.app permissions
- Test AppleScript bridges
- Create launchd plist and load it
- Run a dry-run test
- Show summary of what was set up

7. CONFIG (config.yaml):
Include settings for:
- Email account name, lookback hours, excluded folders, max emails
- Ollama model, host, temperature
- Reminder list name, priority labels
- Schedule time and timezone
- Database path
- Logging preferences

IMPORTANT:
- Use proper error handling and logging
- Make AppleScripts robust (handle Mail.app not running, etc.)
- Ollama prompts should be clear about extracting action items vs informational emails
- Include email links in reminder notes so I can jump back to original email
- Test all components during setup

Please create all files, test them, and provide setup instructions.
