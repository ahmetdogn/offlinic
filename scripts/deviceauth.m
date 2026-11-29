// offlinic-deviceauth: ask macOS to confirm the Mac's owner (Touch ID, or the Mac login password).
// Used only for "Forgot PIN?" (app/deviceauth.py). Fully local: LocalAuthentication, no network.
// Built by scripts/make_app.sh into .venv/bin/offlinic-deviceauth (not in git).
//
//   offlinic-deviceauth "<reason shown in the macOS dialog>"
//   exit 0 = confirmed · 1 = cancelled / failed · 2 = not available on this Mac
#import <Foundation/Foundation.h>
#import <LocalAuthentication/LocalAuthentication.h>

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSString *reason = argc > 1 ? [NSString stringWithUTF8String:argv[1]] : @"reset the Offlinic PIN";
        LAContext *ctx = [[LAContext alloc] init];
        NSError *err = nil;
        // DeviceOwnerAuthentication = Touch ID / Apple Watch, falling back to the Mac login password.
        if (![ctx canEvaluatePolicy:LAPolicyDeviceOwnerAuthentication error:&err]) {
            fprintf(stderr, "not available: %s\n", err.localizedDescription.UTF8String ?: "?");
            return 2;
        }
        __block int rc = 1;
        dispatch_semaphore_t done = dispatch_semaphore_create(0);
        [ctx evaluatePolicy:LAPolicyDeviceOwnerAuthentication localizedReason:reason
                      reply:^(BOOL ok, NSError *e) {
            rc = ok ? 0 : 1;
            if (!ok) fprintf(stderr, "not confirmed: %s\n", e.localizedDescription.UTF8String ?: "?");
            dispatch_semaphore_signal(done);
        }];
        // The dialog stays up until the user answers; the Python side enforces its own timeout.
        dispatch_semaphore_wait(done, DISPATCH_TIME_FOREVER);
        return rc;
    }
}
