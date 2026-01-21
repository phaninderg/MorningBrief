#!/usr/bin/osascript
(*
Update an existing reminder in Apple Reminders app.

Arguments:
  - reminderId: ID of the reminder to update
  - newTitle: New title for the reminder (or "keep" to keep existing)
  - newNotes: New notes for the reminder (or "keep" to keep existing)

Returns:
  JSON string with status
*)

on run argv
    if (count of argv) < 3 then
        return "{\"error\": \"Missing required arguments: reminderId, newTitle, newNotes\"}"
    end if

    set reminderId to item 1 of argv
    set newTitle to item 2 of argv
    set newNotes to item 3 of argv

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

            -- Update title if provided
            if newTitle is not "keep" and newTitle is not "" then
                set name of targetReminder to newTitle
            end if

            -- Update notes if provided
            if newNotes is not "keep" and newNotes is not "" then
                set body of targetReminder to newNotes
            end if

            set reminderName to name of targetReminder
            set reminderName to my escapeJSON(reminderName)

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
