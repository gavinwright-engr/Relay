// Relay for macOS. The bundled UI and local recorder share the window's lifetime.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#import <sys/stat.h>

@interface Relay : NSObject <NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler>
@property(strong) NSWindow *window;
@property(strong) WKWebView *view;
@property(strong) NSTask *service;
@property(strong) NSPipe *control;
@property(strong) NSURL *origin;
@property(strong) NSString *support;
@property BOOL ready, quitting, failed;
@end

@implementation Relay
- (void)fail:(NSString *)message {
    if (self.failed || self.quitting) return;
    self.failed = YES;
    NSAlert *alert = [NSAlert new];
    alert.messageText = @"Relay couldn’t start";
    alert.informativeText = message;
    [alert runModal];
    [NSApp terminate:nil];
}
- (void)menus {
    NSMenu *bar = [NSMenu new];
    NSMenu *app = [[NSMenu alloc] initWithTitle:@"Relay"];
    [bar addItemWithTitle:@"" action:NULL keyEquivalent:@""].submenu = app;
    [app addItemWithTitle:@"About Relay" action:@selector(orderFrontStandardAboutPanel:) keyEquivalent:@""];
    [app addItem:[NSMenuItem separatorItem]];
    [app addItemWithTitle:@"Hide Relay" action:@selector(hide:) keyEquivalent:@"h"];
    [app addItemWithTitle:@"Quit Relay" action:@selector(terminate:) keyEquivalent:@"q"];
    NSMenu *file = [[NSMenu alloc] initWithTitle:@"File"];
    [bar addItemWithTitle:@"File" action:NULL keyEquivalent:@""].submenu = file;
    [file addItemWithTitle:@"Import…" action:@selector(importFile:) keyEquivalent:@"o"].target = self;
    [file addItemWithTitle:@"Close" action:@selector(performClose:) keyEquivalent:@"w"];
    NSMenu *edit = [[NSMenu alloc] initWithTitle:@"Edit"];
    [bar addItemWithTitle:@"Edit" action:NULL keyEquivalent:@""].submenu = edit;
    [edit addItemWithTitle:@"Undo" action:@selector(undo:) keyEquivalent:@"z"];
    [edit addItemWithTitle:@"Redo" action:@selector(redo:) keyEquivalent:@"Z"];
    [edit addItem:[NSMenuItem separatorItem]];
    [edit addItemWithTitle:@"Cut" action:@selector(cut:) keyEquivalent:@"x"];
    [edit addItemWithTitle:@"Copy" action:@selector(copy:) keyEquivalent:@"c"];
    [edit addItemWithTitle:@"Paste" action:@selector(paste:) keyEquivalent:@"v"];
    [edit addItemWithTitle:@"Select All" action:@selector(selectAll:) keyEquivalent:@"a"];
    NSApp.mainMenu = bar;
}
- (void)importFile:(id)sender {
    [self.view evaluateJavaScript:@"document.getElementById('files').click()" completionHandler:nil];
}
- (void)applicationDidFinishLaunching:(NSNotification *)note {
    [self menus];
    self.support = [@"~/Library/Application Support/Wrightec Relay" stringByExpandingTildeInPath];
    [[NSFileManager defaultManager] createDirectoryAtPath:self.support withIntermediateDirectories:YES attributes:nil error:NULL];
    NSRect rect = NSMakeRect(0,0,1060,780);
    self.window = [[NSWindow alloc] initWithContentRect:rect styleMask:NSWindowStyleMaskTitled |
        NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable
        backing:NSBackingStoreBuffered defer:NO];
    self.window.title = @"Relay";
    self.window.delegate = self;
    self.window.releasedWhenClosed = NO;
    self.window.contentMinSize = NSMakeSize(420,490);
    [self.window center];
    [self.window setFrameAutosaveName:@"RelayMain"];
    WKWebViewConfiguration *config = [WKWebViewConfiguration new];
    config.websiteDataStore = [WKWebsiteDataStore nonPersistentDataStore];
    [config.userContentController addScriptMessageHandler:self name:@"relay"];
    self.view = [[WKWebView alloc] initWithFrame:self.window.contentView.bounds configuration:config];
    self.view.navigationDelegate = self;
    self.view.UIDelegate = self;
    self.window.contentView = self.view;
    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];

    NSBundle *bundle = NSBundle.mainBundle;
    self.service = [NSTask new];
    self.service.executableURL = [NSURL fileURLWithPath:[bundle objectForInfoDictionaryKey:@"RelayPython"]];
    self.service.arguments = @[@"-I",@"-B",[bundle.resourcePath stringByAppendingPathComponent:@"runtime/relay.py"],@"--desktop"];
    NSMutableDictionary *env = [NSProcessInfo.processInfo.environment mutableCopy];
    env[@"RELAY_HOME"] = self.support;
    self.service.environment = env;
    self.control = [NSPipe pipe];
    self.service.standardInput = self.control;
    NSPipe *output = [NSPipe pipe];
    self.service.standardOutput = output;
    NSString *log = [self.support stringByAppendingPathComponent:@"desktop.log"];
    [[NSFileManager defaultManager] createFileAtPath:log contents:nil attributes:nil];
    self.service.standardError = [NSFileHandle fileHandleForWritingAtPath:log] ?: NSFileHandle.fileHandleWithNullDevice;
    self.service.terminationHandler = ^(NSTask *task){
        dispatch_async(dispatch_get_main_queue(), ^{
            if (self.quitting) [NSApp replyToApplicationShouldTerminate:YES];
            else if (!self.ready || task.terminationStatus) [self fail:[@"Check the recorder log at " stringByAppendingString:log]];
            else [NSApp terminate:nil];
        });
    };
    NSError *error = nil;
    if (![self.service launchAndReturnError:&error]) { [self fail:error.localizedDescription]; return; }
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{
        NSData *data = output.fileHandleForReading.availableData;
        NSString *line = [[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding];
        NSURL *url = [NSURL URLWithString:[line stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet]];
        dispatch_async(dispatch_get_main_queue(), ^{
            if (![url.scheme isEqual:@"http"] || ![url.host isEqual:@"127.0.0.1"] || !url.port) {
                [self fail:[@"Check the recorder log at " stringByAppendingString:log]]; return;
            }
            self.origin = url;
            [self.view loadRequest:[NSURLRequest requestWithURL:url]];
        });
    });
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,25*NSEC_PER_SEC),dispatch_get_main_queue(),^{
        if (!self.ready) [self fail:@"The library didn’t finish loading. Quit other copies of Relay and try again."];
    });
}
- (void)openSite:(NSURL *)url {
    if ([url.scheme isEqual:@"https"] && !url.user && !url.password && !url.port &&
        [@[@"www.chess.com",@"chess.com",@"lichess.org"] containsObject:url.host.lowercaseString])
        if (![NSWorkspace.sharedWorkspace openURL:url]) {
            NSAlert *notice = [NSAlert new];
            notice.messageText = @"Couldn’t open your browser";
            notice.informativeText = @"Check your default browser or copy the PGN from Preview PGN.";
            [notice runModal];
        }
}
- (void)webView:(WKWebView *)web decidePolicyForNavigationAction:(WKNavigationAction *)action
    decisionHandler:(void (^)(WKNavigationActionPolicy))decision {
    NSURL *url = action.request.URL;
    if (action.targetFrame.isMainFrame && [url.scheme isEqual:@"http"] && [url.host isEqual:self.origin.host] &&
        [url.port isEqual:self.origin.port] && (url.path.length == 0 || [url.path isEqual:@"/"])) {
        decision(WKNavigationActionPolicyAllow); return;
    }
    if (action.navigationType == WKNavigationTypeLinkActivated) [self openSite:url];
    decision(WKNavigationActionPolicyCancel);
}
- (void)webView:(WKWebView *)web runOpenPanelWithParameters:(WKOpenPanelParameters *)params
    initiatedByFrame:(WKFrameInfo *)frame completionHandler:(void (^)(NSArray<NSURL *> *))finish {
    NSOpenPanel *panel = [NSOpenPanel openPanel];
    panel.allowsMultipleSelection = params.allowsMultipleSelection;
    [panel beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse r){
        finish(r == NSModalResponseOK ? panel.URLs : nil);
    }];
}
- (void)userContentController:(WKUserContentController *)controller didReceiveScriptMessage:(WKScriptMessage *)message {
    WKSecurityOrigin *from = message.frameInfo.securityOrigin;
    if (!message.frameInfo.isMainFrame || ![from.protocol isEqual:@"http"] || ![from.host isEqual:self.origin.host] ||
        from.port != self.origin.port.integerValue || ![message.body isKindOfClass:NSDictionary.class]) return;
    NSDictionary *body = message.body;
    NSString *action = body[@"action"];
    if ([action isEqual:@"ready"] && !self.ready && self.service.running) {
        NSError *error = nil;
        if (![self.control.fileHandleForWriting writeData:[@"R" dataUsingEncoding:NSUTF8StringEncoding] error:&error]) {
            [self fail:error.localizedDescription]; return;
        }
        self.ready = YES;
        NSString *flag = [self.support stringByAppendingPathComponent:@"desktop-ready"];
        [NSBundle.mainBundle.bundlePath writeToFile:flag atomically:YES encoding:NSUTF8StringEncoding error:NULL];
    } else if ([action isEqual:@"recorder"] && [body[@"label"] isKindOfClass:NSString.class]) {
        self.window.title = [@"Relay · " stringByAppendingString:body[@"label"]];
    } else if ([action isEqual:@"copy"] && [body[@"text"] isKindOfClass:NSString.class]) {
        NSPasteboard *board = NSPasteboard.generalPasteboard;
        [board clearContents];
        [board setString:body[@"text"] forType:NSPasteboardTypeString];
    } else if ([action isEqual:@"open"] && [body[@"url"] isKindOfClass:NSString.class]) {
        [self openSite:[NSURL URLWithString:body[@"url"]]];
    } else if ([action isEqual:@"save"] && [body[@"data"] isKindOfClass:NSString.class] &&
               [body[@"name"] isKindOfClass:NSString.class]) {
        NSData *bytes = [[NSData alloc] initWithBase64EncodedString:body[@"data"] options:0];
        if (!bytes) return;
        NSSavePanel *panel = [NSSavePanel savePanel];
        panel.nameFieldStringValue = [body[@"name"] lastPathComponent];
        [panel beginSheetModalForWindow:self.window completionHandler:^(NSModalResponse r){
            if (r != NSModalResponseOK) return;
            NSError *error = nil;
            if (![bytes writeToURL:panel.URL options:NSDataWritingAtomic error:&error]) [NSApp presentError:error];
        }];
    }
}
- (BOOL)windowShouldClose:(NSWindow *)window {
    [NSApp terminate:nil];
    return NO;
}
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)app {
    if (!self.service.running) return NSTerminateNow;
    self.quitting = YES;
    [self.control.fileHandleForWriting closeFile];
    return NSTerminateLater;
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        umask(0077);
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        Relay * __attribute__((objc_precise_lifetime)) delegate = [Relay new];
        NSApp.delegate = delegate;
        [NSApp run];
    }
    return 0;
}
