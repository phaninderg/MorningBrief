#!/usr/bin/osascript
(*
Check the status of a reminder in Apple Reminders app.

Arguments:
  - reminderId: ID of the reminder to check

Returns:
  JSON string with reminder status (completed or not)
*)

on run argv
    if (count of argv) < 1 then
        return "{\"error\": \"Missing required argument: reminderId\"}"
    end if

    set reminderId to item 1 of argv

    try
        tell application "Reminders"
            if not running then
                launch
                delay 3
            end if

            -- Find the reminder by ID
            set targetReminder to missing value
            repeat with lst in lists
                repeat with rem in reminders of lst
                    if id of rem is reminderId then
                        set targetReminder to rem
                        exit repeat
                    end if
                end repeat
                if targetReminder is not missing value then exit repeat
            end repeat

            if targetReminder is missing value then
                return "{\"error\": \"Reminder not found with ID: " & reminderId & "\"}"
            end if

            -- Check completion status
            set isComplete to completed of targetReminder
            set reminderName to name of targetReminder
            set reminderName to my escapeJSON(reminderName)

            if isComplete then
                return "{\"success\": true, \"reminder_id\": \"" & reminderId & "\", \"completed\": true, \"reminder_name\": \"" & reminderName & "\"}"
            else
                return "{\"success\": true, \"reminder_id\": \"" & reminderId & "\", \"completed\": false, \"reminder_name\": \"" & reminderName & "\"}"
            end if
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
