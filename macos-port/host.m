/* SPDX-License-Identifier: GPL-2.0-or-later */
#import <AppKit/AppKit.h>
#import <QuartzCore/CAMetalLayer.h>
#include "husk-tl-dvm-javaapp.h"
#include <unistd.h>
static CAMetalLayer *gameLayer;
static NSWindow *gameWindow;
static bool mac_start(const tl_javaapp_config *source) {
    tl_javaapp_config cfg = *source;
    cfg.metal_layer = (__bridge void *)gameLayer;
    cfg.frame_dir = NULL;
    return tl_javaapp_start(&cfg);
}
static void mac_main_loop(void) {
    [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
    [NSApp finishLaunching];
    [NSApp activateIgnoringOtherApps:YES];
    [NSApp run];
}
#define main harness_main
#define tl_javaapp_start mac_start
#define tl_web_main_loop mac_main_loop
#include HUSK_JAVAAPP_SOURCE
#undef main
#undef tl_javaapp_start
#undef tl_web_main_loop

@interface GameView : NSView
@end
@implementation GameView
- (BOOL)acceptsFirstResponder { return YES; }
- (BOOL)isFlipped { return YES; }
- (void)touch:(NSEvent *)event phase:(int)phase {
    NSPoint p = [self convertPoint:event.locationInWindow fromView:nil];
    tl_javaapp_touch(phase,0,p.x / self.bounds.size.width * 1748.0,p.y / self.bounds.size.height * 804.0);
}
- (void)mouseDown:(NSEvent *)event { [self.window makeFirstResponder:self]; [self touch:event phase:0]; }
- (void)mouseDragged:(NSEvent *)event { [self touch:event phase:1]; }
- (void)mouseUp:(NSEvent *)event { [self touch:event phase:2]; }
- (void)keyDown:(NSEvent *)event {
    if(event.keyCode==53) tl_javaapp_back();
    else if(event.characters.length) tl_javaapp_text(event.characters.UTF8String);
}
@end
@interface GameDelegate : NSObject <NSWindowDelegate>
@end
@implementation GameDelegate
- (BOOL)windowShouldClose:(NSWindow *)sender { tl_javaapp_set_paused(true); usleep(2500000); exit(0); return YES; }
- (void)quit:(id)sender { [self windowShouldClose:gameWindow]; }


@end
int main(int argc,char **argv) {
    @autoreleasepool {
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        GameDelegate *delegate=[GameDelegate new];
        gameWindow=[[NSWindow alloc] initWithContentRect:NSMakeRect(120,180,874,402) styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable backing:NSBackingStoreBuffered defer:NO];
        gameWindow.title=@"魔女兵器 · Mac 離線版";
        gameWindow.delegate=delegate;
        GameView *view=[[GameView alloc] initWithFrame:gameWindow.contentView.bounds];
        gameLayer=[CAMetalLayer layer]; gameLayer.pixelFormat=MTLPixelFormatBGRA8Unorm;
        gameLayer.framebufferOnly=YES; gameLayer.opaque=YES; gameLayer.contentsScale=2;
        gameLayer.drawableSize=CGSizeMake(1748,804);
        view.wantsLayer=YES; view.layer=gameLayer; gameWindow.contentView=view;
        NSMenu *menu=[NSMenu new]; NSMenuItem *item=[NSMenuItem new]; [menu addItem:item];
        NSMenu *appMenu=[NSMenu new]; NSMenuItem *quit=[[NSMenuItem alloc] initWithTitle:@"結束魔女兵器" action:@selector(quit:) keyEquivalent:@"q"];
        quit.target=delegate; [appMenu addItem:quit]; item.submenu=appMenu; NSApp.mainMenu=menu;
        [gameWindow makeKeyAndOrderFront:nil]; [gameWindow makeFirstResponder:view];
        return harness_main(argc,argv);
    }
}
