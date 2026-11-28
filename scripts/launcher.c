/*
 * Offlinic.app launcher (built by scripts/make_app.sh).
 *
 * Why a compiled launcher instead of a shell script: macOS attributes privacy permissions
 * (microphone) to the "responsible" process. If the bundle's executable exec()s Python, the
 * responsible code becomes python.org's Python, which declares no microphone usage, and macOS
 * silently refuses. This launcher stays alive as the parent, so the microphone request is made on
 * behalf of Offlinic.app, whose Info.plist declares NSMicrophoneUsageDescription.
 *
 * It runs: /usr/bin/arch -arm64 <ROOT>/.venv/bin/python -m app.main [args]
 * (arm64 forced: universal2 Python launched from a bundle may otherwise start under Rosetta).
 */
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>

#ifndef OFFLINIC_ROOT
#error "compile with -DOFFLINIC_ROOT=\"/path/to/offlinic\""
#endif

extern char **environ;
static pid_t child = 0;

static void forward(int sig) {
    if (child > 0) kill(child, sig);
}

int main(int argc, char **argv) {
    const char *root = OFFLINIC_ROOT;
    char python[4096], logpath[4096];
    snprintf(python, sizeof python, "%s/.venv/bin/python", root);
    if (access(python, X_OK) != 0 || chdir(root) != 0) {
        system("/usr/bin/osascript -e 'display alert \"Offlinic is not set up\" message "
               "\"Run scripts/setup.sh in the Offlinic folder first (or the folder was moved: run "
               "scripts/make_app.sh again).\" as critical'");
        return 1;
    }
    umask(077);
    /* Finder/Dock apps get a minimal PATH: make Homebrew's ffmpeg/ffprobe visible. */
    setenv("PATH", "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", 1);

    const char *home = getenv("HOME");
    snprintf(logpath, sizeof logpath, "%s/Library/Logs/Offlinic.log", home ? home : "/tmp");
    posix_spawn_file_actions_t fa;
    posix_spawn_file_actions_init(&fa);
    posix_spawn_file_actions_addopen(&fa, STDOUT_FILENO, logpath, O_WRONLY | O_CREAT | O_APPEND, 0600);
    posix_spawn_file_actions_adddup2(&fa, STDOUT_FILENO, STDERR_FILENO);

    char *args[64];
    int n = 0;
    args[n++] = "/usr/bin/arch";
    args[n++] = "-arm64";
    args[n++] = python;
    args[n++] = "-m";
    args[n++] = "app.main";
    for (int i = 1; i < argc && n < 63; i++) {
        if (strncmp(argv[i], "-psn_", 5) == 0) continue; /* Finder process serial number */
        args[n++] = argv[i];
    }
    args[n] = NULL;

    signal(SIGTERM, forward);
    signal(SIGINT, forward);
    signal(SIGHUP, forward);
    if (posix_spawn(&child, "/usr/bin/arch", &fa, NULL, args, environ) != 0) {
        perror("posix_spawn");
        return 1;
    }
    int status = 0;
    while (waitpid(child, &status, 0) < 0) {
        /* interrupted by a forwarded signal: keep waiting for the child */
    }
    return WIFEXITED(status) ? WEXITSTATUS(status) : 1;
}
