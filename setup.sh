#!/bin/bash
# Setup script for Morning Brief system

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Project paths - dynamically resolve to script location
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_DIR/venv"
SCRIPTS_DIR="$PROJECT_DIR/scripts"
APPLESCRIPT_DIR="$PROJECT_DIR/applescripts"
CONFIG_FILE="$PROJECT_DIR/config.yaml"
LAUNCHD_PLIST="$HOME/Library/LaunchAgents/com.morningbrief.daily.plist"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Morning Brief System - Setup${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Function to print status messages
print_status() {
    echo -e "${BLUE}[*]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    print_error "This script is designed for macOS only"
    exit 1
fi

print_success "Running on macOS"

# Check Python 3
print_status "Checking Python installation..."
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed. Please install Python 3.8 or later."
    exit 1
fi

PYTHON_VERSION=$(python3 --version | awk '{print $2}')
print_success "Python $PYTHON_VERSION found"

# Check pip
if ! command -v pip3 &> /dev/null; then
    print_error "pip3 is not installed. Please install pip."
    exit 1
fi
print_success "pip3 found"

# Create virtual environment
print_status "Creating virtual environment..."
if [ -d "$VENV_DIR" ]; then
    print_warning "Virtual environment already exists, skipping..."
else
    python3 -m venv "$VENV_DIR"
    print_success "Virtual environment created"
fi

# Activate virtual environment
print_status "Activating virtual environment..."
source "$VENV_DIR/bin/activate"
print_success "Virtual environment activated"

# Upgrade pip
print_status "Upgrading pip..."
pip install --upgrade pip > /dev/null 2>&1
print_success "pip upgraded"

# Install dependencies
print_status "Installing Python dependencies..."
pip install -r "$PROJECT_DIR/requirements.txt"
print_success "Dependencies installed"

# Check Ollama
print_status "Checking Ollama installation..."
if ! command -v ollama &> /dev/null; then
    print_error "Ollama is not installed"
    echo ""
    echo "Please install Ollama from: https://ollama.ai"
    echo "Then run: ollama pull llama3.1:8b"
    exit 1
fi
print_success "Ollama found"

# Check if Ollama is running
print_status "Checking if Ollama is running..."
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    print_warning "Ollama is not running. Starting Ollama..."
    # Try to start Ollama (this may vary based on how Ollama is installed)
    ollama serve > /dev/null 2>&1 &
    sleep 3
fi

# Check if llama3.1:8b model is available
print_status "Checking for llama3.1:8b model..."
if ollama list | grep -q "llama3.1:8b"; then
    print_success "llama3.1:8b model found"
else
    print_warning "llama3.1:8b model not found"
    echo ""
    read -p "Would you like to pull the model now? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        print_status "Pulling llama3.1:8b model (this may take a while)..."
        ollama pull llama3.1:8b
        print_success "Model downloaded"
    else
        print_error "Model is required. Please run: ollama pull llama3.1:8b"
        exit 1
    fi
fi

# Test Ollama connection
print_status "Testing Ollama connection..."
cat > /tmp/test_ollama.py << 'EOF'
import sys
sys.path.insert(0, '/Users/phaninder.gattu/CascadeProjects/MorningBrief/scripts')
import yaml
from llm_analyzer import LLMAnalyzer

with open('/Users/phaninder.gattu/CascadeProjects/MorningBrief/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

analyzer = LLMAnalyzer(config)
if analyzer.test_connection():
    print("SUCCESS")
else:
    print("FAILED")
EOF

OLLAMA_TEST_RESULT=$(python3 /tmp/test_ollama.py)
if [ "$OLLAMA_TEST_RESULT" == "SUCCESS" ]; then
    print_success "Ollama connection successful"
else
    print_error "Ollama connection failed"
    exit 1
fi
rm /tmp/test_ollama.py

# Request Mail.app permissions
print_status "Checking Mail.app permissions..."
echo ""
print_warning "The system will now request permission to access Mail.app"
print_warning "Please click 'OK' when the permission dialog appears"
echo ""
read -p "Press Enter to continue..."

# Test Mail.app access
osascript -e 'tell application "Mail" to get name of accounts' > /dev/null 2>&1 || true
print_success "Mail.app permission requested"

# Request Reminders.app permissions
print_status "Checking Reminders.app permissions..."
echo ""
print_warning "The system will now request permission to access Reminders.app"
print_warning "Please click 'OK' when the permission dialog appears"
echo ""
read -p "Press Enter to continue..."

# Test Reminders.app access
osascript -e 'tell application "Reminders" to get name of lists' > /dev/null 2>&1 || true
print_success "Reminders.app permission requested"

# Test AppleScript bridges
print_status "Testing AppleScript bridges..."

# Test fetch_emails (just syntax check)
if osascript -e "$(cat $APPLESCRIPT_DIR/fetch_emails.applescript)" "Exchange" "1" "1" "Trash" > /dev/null 2>&1; then
    print_success "Email fetcher AppleScript working"
else
    print_warning "Email fetcher AppleScript may have issues (this is normal during setup)"
fi

# Create the reminder list
print_status "Creating 'Work Action Items' reminder list..."
osascript << EOF > /dev/null 2>&1 || true
tell application "Reminders"
    if not (exists list "Work Action Items") then
        make new list with properties {name:"Work Action Items"}
    end if
end tell
EOF
print_success "Reminder list ready"

# Create launchd plist
print_status "Creating launchd plist for scheduling..."

cat > "$LAUNCHD_PLIST" << EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.morningbrief.daily</string>

    <key>ProgramArguments</key>
    <array>
        <string>$VENV_DIR/bin/python3</string>
        <string>$SCRIPTS_DIR/main.py</string>
        <string>--config</string>
        <string>$CONFIG_FILE</string>
    </array>

    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>10</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>

    <key>StandardOutPath</key>
    <string>$PROJECT_DIR/logs/launchd.out.log</string>

    <key>StandardErrorPath</key>
    <string>$PROJECT_DIR/logs/launchd.err.log</string>

    <key>RunAtLoad</key>
    <false/>

    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
EOF

print_success "Launchd plist created"

# Load launchd plist
print_status "Loading launchd plist..."
launchctl unload "$LAUNCHD_PLIST" 2>/dev/null || true
launchctl load "$LAUNCHD_PLIST"
print_success "Launchd plist loaded (scheduled for 10:00 AM IST daily)"

# Run dry-run test
print_status "Running dry-run test..."
echo ""
echo -e "${YELLOW}======================== DRY RUN OUTPUT ========================${NC}"
"$VENV_DIR/bin/python3" "$SCRIPTS_DIR/main.py" --config "$CONFIG_FILE" --dry-run
echo -e "${YELLOW}================================================================${NC}"
echo ""
print_success "Dry-run test completed"

# Summary
echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Setup completed successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${BLUE}Summary:${NC}"
echo "  • Virtual environment: $VENV_DIR"
echo "  • Configuration file: $CONFIG_FILE"
echo "  • Database: $PROJECT_DIR/data/morning_brief.db"
echo "  • Logs directory: $PROJECT_DIR/logs"
echo "  • Scheduled to run: Daily at 10:00 AM IST"
echo ""
echo -e "${BLUE}Next steps:${NC}"
echo "  1. Review configuration in: $CONFIG_FILE"
echo "  2. Test manually: $VENV_DIR/bin/python3 $SCRIPTS_DIR/main.py"
echo "  3. Check logs: tail -f $PROJECT_DIR/logs/morning_brief_*.log"
echo "  4. View reminders in: Reminders.app > Work Action Items"
echo ""
echo -e "${BLUE}Useful commands:${NC}"
echo "  • Run manually: $VENV_DIR/bin/python3 $SCRIPTS_DIR/main.py"
echo "  • Run dry-run: $VENV_DIR/bin/python3 $SCRIPTS_DIR/main.py --dry-run"
echo "  • Check schedule: launchctl list | grep morningbrief"
echo "  • Unload schedule: launchctl unload $LAUNCHD_PLIST"
echo "  • Reload schedule: launchctl load $LAUNCHD_PLIST"
echo ""
print_success "All done! Morning Brief is ready to use."
