#!/usr/bin/osascript
(*
Fetch emails from Mac Mail app for Morning Brief system.

Arguments:
  - accountName: Name of the mail account (e.g., "Exchange")
  - lookbackHours: Number of hours to look back for emails
  - maxEmails: Maximum number of emails to fetch
  - excludedFolders: Comma-separated list of folders to exclude

Returns:
  JSON string with email data
*)

on run argv
    if (count of argv) < 4 then
        return "{\"error\": \"Missing required arguments: accountName, lookbackHours, maxEmails, excludedFolders\"}"
    end if

    set accountName to item 1 of argv
    set lookbackHours to (item 2 of argv) as integer
    set maxEmails to (item 3 of argv) as integer
    set excludedFolders to item 4 of argv

    -- Parse excluded folders
    set AppleScript's text item delimiters to ","
    set excludedList to text items of excludedFolders
    set AppleScript's text item delimiters to ""

    -- Calculate cutoff date
    set cutoffDate to (current date) - (lookbackHours * hours)

    set emailList to {}
    set emailCount to 0

    try
        tell application "Mail"
            if not running then
                launch
                delay 5
            end if

            -- Find the account
            set targetAccount to missing value
            repeat with acc in accounts
                if name of acc is accountName then
                    set targetAccount to acc
                    exit repeat
                end if
            end repeat

            if targetAccount is missing value then
                return "{\"error\": \"Account not found: " & accountName & "\"}"
            end if

            -- Get all mailboxes first to enable better processing
            set allMailboxes to mailboxes of targetAccount
            set mailboxCount to count of allMailboxes

            -- Iterate through mailboxes in the account
            repeat with mboxIndex from 1 to mailboxCount
                if emailCount ≥ maxEmails then exit repeat

                set mbox to item mboxIndex of allMailboxes
                set mailboxName to name of mbox

                -- Check if mailbox should be excluded
                set shouldExclude to false
                repeat with excludedFolder in excludedList
                    if mailboxName contains excludedFolder then
                        set shouldExclude to true
                        exit repeat
                    end if
                end repeat

                if not shouldExclude then
                    try
                        -- Get messages reference (this is still slow but unavoidable)
                        set msgs to messages of mbox
                        set msgCount to count of msgs

                        -- Skip empty mailboxes
                        if msgCount > 0 then
                            log "Processing mailbox: " & mailboxName & " (" & msgCount & " messages)"

                        -- Process messages in reverse (newest first, usually more efficient)
                        -- Check up to 100 most recent messages per mailbox max
                        set startIndex to 1
                        set endIndex to msgCount
                        if msgCount > 100 then
                            set startIndex to msgCount - 100
                        end if

                        repeat with msgIndex from startIndex to endIndex
                            if emailCount ≥ maxEmails then exit repeat

                            try
                                set msg to item msgIndex of msgs

                                -- Check date FIRST before accessing other properties (faster)
                                set msgDate to date received of msg

                                -- Skip if message is outside timeframe
                                if msgDate ≥ cutoffDate then
                                    -- Now get other properties (only for messages within timeframe)
                                set msgSubject to subject of msg
                                set msgSender to sender of msg
                                set msgId to message id of msg
                                set msgDateStr to my formatDate(msgDate)

                                -- Get content (this is the slowest operation)
                                set msgContent to content of msg

                                -- Extract sender email from "Name <email>" format
                                set senderEmail to ""
                                if msgSender contains "<" and msgSender contains ">" then
                                    set emailStart to offset of "<" in msgSender
                                    set emailEnd to offset of ">" in msgSender
                                    set senderEmail to text (emailStart + 1) thru (emailEnd - 1) of msgSender
                                    set senderName to text 1 thru (emailStart - 2) of msgSender
                                else
                                    set senderEmail to msgSender
                                    set senderName to msgSender
                                end if

                                -- Escape special characters for JSON
                                set msgSubject to my escapeJSON(msgSubject)
                                set senderName to my escapeJSON(senderName)
                                set senderEmail to my escapeJSON(senderEmail)
                                set msgContent to my escapeJSON(msgContent)
                                set msgId to my escapeJSON(msgId)

                                -- Build JSON object for this email
                                set emailJSON to "{" & ¬
                                    "\"email_id\": \"" & msgId & "\", " & ¬
                                    "\"subject\": \"" & msgSubject & "\", " & ¬
                                    "\"sender\": \"" & senderName & "\", " & ¬
                                    "\"sender_email\": \"" & senderEmail & "\", " & ¬
                                    "\"received_date\": \"" & msgDateStr & "\", " & ¬
                                    "\"body\": \"" & msgContent & "\", " & ¬
                                    "\"mailbox\": \"" & mailboxName & "\"" & ¬
                                    "}"

                                set end of emailList to emailJSON
                                set emailCount to emailCount + 1

                                    -- Log progress every 10 emails
                                    if emailCount mod 10 = 0 then
                                        log "Fetched " & emailCount & " emails so far..."
                                    end if
                                end if

                            on error errMsg
                                -- Skip problematic messages silently (don't log each one to reduce overhead)
                            end try
                        end repeat
                        end if
                    on error errMsg
                        log "Error accessing mailbox " & mailboxName & ": " & errMsg
                    end try
                end if
            end repeat
        end tell

        -- Build final JSON array
        set AppleScript's text item delimiters to ", "
        set emailsJSON to emailList as text
        set AppleScript's text item delimiters to ""

        return "{\"success\": true, \"count\": " & emailCount & ", \"emails\": [" & emailsJSON & "]}"

    on error errMsg
        return "{\"error\": \"" & my escapeJSON(errMsg) & "\"}"
    end try
end run

-- Helper function to format date as ISO 8601
on formatDate(theDate)
    set y to year of theDate as string
    set m to month of theDate as integer
    if m < 10 then set m to "0" & m
    set d to day of theDate
    if d < 10 then set d to "0" & d
    set h to hours of theDate
    if h < 10 then set h to "0" & h
    set min to minutes of theDate
    if min < 10 then set min to "0" & min
    set s to seconds of theDate
    if s < 10 then set s to "0" & s

    return y & "-" & m & "-" & d & "T" & h & ":" & min & ":" & s
end formatDate

-- Helper function to escape special characters for JSON
on escapeJSON(theText)
    set theText to my replaceText(theText, "\\", "\\\\")
    set theText to my replaceText(theText, "\"", "\\\"")
    set theText to my replaceText(theText, return, "\\n")
    set theText to my replaceText(theText, linefeed, "\\n")
    set theText to my replaceText(theText, tab, "\\t")
    -- Limit length to prevent excessive data
    if length of theText > 2000 then
        set theText to text 1 thru 2000 of theText
    end if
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
