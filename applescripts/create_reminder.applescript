#!/usr/bin/osascript
(*
Create a reminder in Apple Reminders app.

Arguments:
  - listName: Name of the reminder list
  - reminderTitle: Title/name of the reminder
  - reminderNotes: Notes/body of the reminder
  - dueDate: Due date (optional, ISO format or "none")

Returns:
  JSON string with reminder ID and status
*)

on run argv
    if (count of argv) < 3 then
        return "{\"error\": \"Missing required arguments: listName, reminderTitle, reminderNotes\"}"
    end if

    set listName to item 1 of argv
    set reminderTitle to item 2 of argv
    set reminderNotes to item 3 of argv

    set hasDueDate to false
    set dueDate to missing value
    if (count of argv) ≥ 4 then
        set dueDateStr to item 4 of argv
        if dueDateStr is not "none" and dueDateStr is not "" then
            try
                set dueDate to date dueDateStr
                set hasDueDate to true
            on error
                -- Invalid date format, skip it
                set hasDueDate to false
            end try
        end if
    end if

    try
        tell application "Reminders"
            if not running then
                launch
                delay 3
            end if

            -- Find or create the list
            set targetList to missing value
            repeat with lst in lists
                if name of lst is listName then
                    set targetList to lst
                    exit repeat
                end if
            end repeat

            -- Create list if it doesn't exist
            if targetList is missing value then
                set targetList to make new list with properties {name:listName}
            end if

            -- Create the reminder
            if hasDueDate then
                set newReminder to make new reminder at end of targetList with properties {name:reminderTitle, body:reminderNotes, due date:dueDate}
            else
                set newReminder to make new reminder at end of targetList with properties {name:reminderTitle, body:reminderNotes}
            end if

            -- Get the reminder ID
            set reminderId to id of newReminder
            set reminderName to name of newReminder

            -- Escape for JSON
            set reminderName to my escapeJSON(reminderName)
            set reminderId to my escapeJSON(reminderId)

            return "{\"success\": true, \"reminder_id\": \"" & reminderId & "\", \"reminder_name\": \"" & reminderName & "\"}"
        end tell

    on error errMsg
        set errMsg to my escapeJSON(errMsg)
        return "{\"error\": \"" & errMsg & "\"}"
    end try
end run

-- Helper function to escape special characters for JSON
on escapeJSON(theText)
    set theText to my replaceText(theText, "\\", "\\\\")
    set theText to my replaceText(theText, "\"", "\\\"")
    set theText to my replaceText(theText, return, "\\n")
    set theText to my replaceText(theText, linefeed, "\\n")
    set theText to my replaceText(theText, tab, "\\t")
    return theText
end escapeJSON

-- Helper function to replace text
on replaceText(theText, searchString, replacementString)
    set AppleScript's text item delimiters to searchString
    set textItems to text items of theText
    set AppleScript's text item delimiters to replacementString
    set theText to textItems as text
    set AppleScript's text item delimiters to ""
    return theText
end replaceText
