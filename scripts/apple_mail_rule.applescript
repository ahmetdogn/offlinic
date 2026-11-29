-- Offlinic: action script for an Apple Mail rule ("Run AppleScript") that runs on every message.
-- Saves the raw source of a message as an .eml file into Offlinic's inbox/mail/, but only if the
-- message's Mail account is selected in Offlinic (Mail accounts dialog -> var/mail_accounts.txt).
-- No selection: nothing is saved. Apple Mail fetches the mail; Offlinic never opens a connection.
-- Each saved Message-ID is appended to var/mail_imported.txt, so Offlinic's "Import existing mails"
-- does not save it a second time.
-- Installed by scripts/install_apple_mail_rule.sh, which fills in the paths below.

property inboxMail : "__OFFLINIC_INBOX_MAIL__"
property accountsFile : "__OFFLINIC_ACCOUNTS_FILE__"
property importedFile : "__OFFLINIC_IMPORTED_FILE__"

using terms from application "Mail"
	on perform mail action with messages theMessages for rule theRule
		set allowed to my selectedAccounts()
		if (count of allowed) is 0 then return
		repeat with m in theMessages
			try
				tell application "Mail" to set accId to id of account of mailbox of m
				if allowed contains accId then my saveMessage(m)
			on error errMsg
				do shell script "logger -t offlinic-mail-rule " & quoted form of ("could not save a message: " & errMsg)
			end try
		end repeat
	end perform mail action with messages
end using terms from

-- Account ids chosen in Offlinic, one per line. Missing or unreadable file: none.
on selectedAccounts()
	try
		set txt to read (POSIX file accountsFile) as «class utf8»
	on error
		return {}
	end try
	set ids to {}
	repeat with p in paragraphs of txt
		set p to p as text
		if length of p is 36 then set end of ids to p
	end repeat
	return ids
end selectedAccounts

on saveMessage(m)
	tell application "Mail" to set src to source of m
	set stamp to do shell script "date +%Y%m%d-%H%M%S-$(uuidgen | cut -c1-8)"
	-- Write to a .part file first: the watcher only picks up .eml, so it never reads a half-written mail.
	set partPath to inboxMail & "/mail-" & stamp & ".part"
	set emlPath to inboxMail & "/mail-" & stamp & ".eml"
	set fh to open for access (POSIX file partPath) with write permission
	try
		set eof fh to 0
		write src to fh as «class utf8»
		close access fh
	on error errMsg
		close access fh
		error errMsg
	end try
	do shell script "chmod 600 " & quoted form of partPath & " && mv " & quoted form of partPath & " " & quoted form of emlPath
	try
		tell application "Mail" to set mid to message id of m
		do shell script "umask 077; printf '%s\\n' " & quoted form of mid & " >> " & quoted form of importedFile
	end try
end saveMessage
