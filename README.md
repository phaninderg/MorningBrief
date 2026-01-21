# Morning Brief

Automated email action item scanner that creates Apple Reminders from your Mac Mail inbox using LLM analysis.

## Overview

Morning Brief scans your Mac Mail app for action items in the last 48 hours and automatically creates prioritized reminders in Apple Reminders. It uses Ollama (llama3.1:8b) to intelligently identify emails that require action and extract key information.

## Features

- Scans Mac Mail (Exchange account) for emails requiring action
- Uses local LLM (Ollama) to analyze emails and determine priority
- Creates Apple Reminders with priority labels and email links
- Tracks state in SQLite database to avoid duplicates
- Updates existing reminders with "Day 2, Day 3..." counters
- Runs automatically at 10:00 AM IST daily via launchd
- Comprehensive logging for debugging

## Prerequisites

- macOS (tested on macOS 13+)
- Python 3.8 or later
- Ollama installed with llama3.1:8b model
- Mac Mail configured with Exchange account
- Admin access

## Installation

### 1. Install Ollama

If not already installed:

```bash
# Install Ollama from https://ollama.ai
# Then pull the model
ollama pull llama3.1:8b
```

### 2. Clone and Setup

```bash
# Clone the repository (or download and extract)
cd /path/to/your/projects
git clone <repository-url> MorningBrief
cd MorningBrief

# Run the setup script
./setup.sh
```

The setup script will:
- Create Python virtual environment
- Install dependencies
- Test Ollama connection
- Request Mail.app and Reminders.app permissions
- Test AppleScript bridges
- Create "Work Action Items" reminder list
- Install launchd schedule for daily runs
- Run a dry-run test

### 3. Grant Permissions

During setup, you'll be prompted to grant permissions:
- **Mail.app**: Click "OK" to allow access to read emails
- **Reminders.app**: Click "OK" to allow creating/updating reminders

## Project Structure

```
MorningBrief/
├── config.yaml                          # Configuration file
├── requirements.txt                     # Python dependencies
├── setup.sh                             # Installation script
├── README.md                            # This file
├── scripts/                             # Python modules
│   ├── main.py                          # Main orchestration script
│   ├── database.py                      # SQLite operations
│   ├── email_fetcher.py                 # Email fetching via AppleScript
│   ├── llm_analyzer.py                  # Ollama LLM analysis
│   └── reminder_manager.py              # Reminder creation/updates
├── applescripts/                        # AppleScript bridges
│   ├── fetch_emails.applescript         # Fetch emails from Mail.app
│   ├── create_reminder.applescript      # Create reminder
│   ├── update_reminder.applescript      # Update reminder
│   └── check_reminder_status.applescript # Check completion status
├── data/                                # SQLite database
│   └── morning_brief.db
└── logs/                                # Log files
    └── morning_brief_YYYYMMDD.log
```

## Configuration

Edit `config.yaml` to customize behavior:

```yaml
email:
  account_name: "Exchange"              # Your Mail account name
  lookback_hours: 48                    # How far back to scan
  max_emails: 50                        # Max emails per run
  excluded_folders:                     # Folders to skip
    - "Sent Messages"
    - "Deleted Items"
    - "Junk"

ollama:
  model: "llama3.1:8b"                  # Model to use
  host: "http://localhost:11434"        # Ollama host
  temperature: 0.3                      # LLM temperature

reminders:
  list_name: "Work Action Items"        # Reminder list name
  priority_labels:
    URGENT: "🔴 URGENT"
    HIGH: "🟠 HIGH"
    MEDIUM: "🟡 MEDIUM"
    LOW: "🟢 LOW"
  day_counter_enabled: true             # Add day counters

schedule:
  time: "10:00"                         # Run time (24-hour)
  timezone: "Asia/Kolkata"              # Timezone (IST)
```

## Usage

### Manual Run

Run immediately from the project directory:

```bash
cd MorningBrief
./venv/bin/python3 scripts/main.py
```

### Dry Run (Test Mode)

Test without creating reminders:

```bash
./venv/bin/python3 scripts/main.py --dry-run
```

### Scheduled Run

The system runs automatically at 10:00 AM IST daily via launchd.

Check schedule status:

```bash
launchctl list | grep morningbrief
```

### View Logs

```bash
# Today's log
tail -f logs/morning_brief_$(date +%Y%m%d).log

# All logs
ls -la logs/
```

### View Reminders

Open Reminders.app and check the "Work Action Items" list.

## How It Works

1. **Email Fetching**: AppleScript fetches emails from Mail.app from the last 48 hours
2. **LLM Analysis**: Each email is analyzed by Ollama to determine:
   - Is it an action item?
   - Priority level (URGENT, HIGH, MEDIUM, LOW)
   - What needs to be done
   - Who requested it
   - Deadline (if mentioned)
3. **Reminder Creation**: Action items get reminders in "Work Action Items" list
4. **State Tracking**: SQLite database tracks which emails have reminders
5. **Daily Updates**: On subsequent runs:
   - Checks reminder completion status
   - Updates pending reminders with "Day 2", "Day 3" counters
   - Skips already-processed emails

## Priority Levels

The LLM categorizes action items into four priority levels:

- **🔴 URGENT**: Critical issues, production problems, immediate approvals, due today
- **🟠 HIGH**: Important approvals, upcoming meetings (within 2 days), time-sensitive tasks
- **🟡 MEDIUM**: Regular tasks, meetings (3-7 days out), review requests, training
- **🟢 LOW**: FYI with optional action, low-priority reviews, informational items

## Database

SQLite database tracks email-reminder state:

```bash
# View database
sqlite3 data/morning_brief.db

# Useful queries
sqlite> SELECT priority, COUNT(*) FROM email_reminders WHERE is_completed = 0 GROUP BY priority;
sqlite> SELECT subject, days_pending FROM email_reminders WHERE is_completed = 0 ORDER BY days_pending DESC;
```

## Troubleshooting

### Ollama Not Running

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama
ollama serve
```

### Permission Issues

Re-grant permissions:

```bash
# Mail.app
osascript -e 'tell application "Mail" to get name of accounts'

# Reminders.app
osascript -e 'tell application "Reminders" to get name of lists'
```

### Schedule Not Running

```bash
# Unload and reload schedule
launchctl unload ~/Library/LaunchAgents/com.morningbrief.daily.plist
launchctl load ~/Library/LaunchAgents/com.morningbrief.daily.plist

# Check for errors
cat logs/launchd.err.log
```

### No Emails Found

Check:
1. Mail.app is open and synced
2. Account name in config.yaml matches Mail.app
3. Lookback hours covers the period you expect
4. Excluded folders aren't catching all emails

### Reminders Not Created

Check:
1. Reminders.app permissions granted
2. "Work Action Items" list exists
3. AppleScript logs for errors: `logs/morning_brief_*.log`

## Customization

### Change Schedule

Edit the launchd plist:

```bash
nano ~/Library/LaunchAgents/com.morningbrief.daily.plist

# Change Hour/Minute values, then reload
launchctl unload ~/Library/LaunchAgents/com.morningbrief.daily.plist
launchctl load ~/Library/LaunchAgents/com.morningbrief.daily.plist
```

### Use Different Model

Edit `config.yaml`:

```yaml
ollama:
  model: "llama3.2:latest"  # Or any other Ollama model
```

Then pull the model:

```bash
ollama pull llama3.2:latest
```

### Exclude More Folders

Edit `config.yaml`:

```yaml
email:
  excluded_folders:
    - "Sent Messages"
    - "Deleted Items"
    - "Junk"
    - "Your Custom Folder"
```

## Uninstallation

```bash
# Stop scheduled runs
launchctl unload ~/Library/LaunchAgents/com.morningbrief.daily.plist
rm ~/Library/LaunchAgents/com.morningbrief.daily.plist

# Remove project (adjust path to your installation)
cd /path/to/your/projects
rm -rf MorningBrief
```

## Security & Privacy

- All processing happens locally on your Mac
- Emails never leave your machine
- Ollama runs locally (no cloud API calls)
- Database stored locally
- Only you can access your reminders

## Contributing

This is a personal automation project, but feel free to fork and adapt for your needs.

## Support

For issues or questions:
1. Check logs: `logs/morning_brief_*.log`
2. Run with `--dry-run` to test without creating reminders
3. Review configuration in `config.yaml`

## Notes

- All paths in `config.yaml` are relative to the project root directory
- The system uses AppleScript to interact with Mac Mail and Reminders
- Email analysis happens locally using Ollama - no data leaves your machine
- Compatible with macOS 13+ (earlier versions may work but are untested)

## License

MIT License - See LICENSE file for details.
