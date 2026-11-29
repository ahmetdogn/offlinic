-- Offlinic: action script for an Apple Mail rule ("Run AppleScript").
-- Saves the raw source of each matching message as an .eml file into Offlinic's inbox/mail/.
-- Apple Mail fetches the mail; Offlinic itself never opens a network connection.
-- Installed by scripts/install_apple_mail_rule.sh, which fills in the inbox path below.

property inboxMail : "__OFFLINIC_INBOX_MAIL__"

using terms from application "Mail"
	on perform mail action with messages theMessages for rule theRule
		repeat with m in theMessages
			try
				my saveMessage(m)
			on error errMsg
				do shell script "logger -t offlinic-mail-rule " & quoted form of ("could not save a message: " & errMsg)
			end try
		end repeat
	end perform mail action with messages
end using terms from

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
end saveMessage
