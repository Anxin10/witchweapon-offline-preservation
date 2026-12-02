#import <AppKit/AppKit.h>
int main(int argc,char **argv) {
    @autoreleasepool {
        [NSApplication sharedApplication]; [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular]; [NSApp finishLaunching]; [NSApp activateIgnoringOtherApps:YES];
        NSAlert *choose=[NSAlert new]; choose.messageText=@"魔女兵器 · 手動同步存檔";
        choose.informativeText=@"請先結束 Mac 遊戲，並在 iPhone 從多工畫面關閉 LiveContainer。選擇來源，將覆蓋另一台的進度；覆蓋前會自動備份。";
        [choose addButtonWithTitle:@"iPhone → Mac"]; [choose addButtonWithTitle:@"Mac → iPhone"]; [choose addButtonWithTitle:@"取消"];
        NSModalResponse answer=[choose runModal];
        if(answer==NSAlertThirdButtonReturn) return 0;
        NSString *action=answer==NSAlertFirstButtonReturn?@"pull":@"push";
        NSString *script=[[NSBundle mainBundle].resourcePath stringByAppendingPathComponent:@"sync.py"];
        NSPanel *panel=[[NSPanel alloc] initWithContentRect:NSMakeRect(0,0,440,110) styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
        panel.title=@"正在同步存檔"; [panel center];
        NSTextField *label=[NSTextField labelWithString:@"正在備份及傳送，請保持兩邊遊戲關閉…"]; label.frame=NSMakeRect(20,45,400,28); [panel.contentView addSubview:label]; [panel makeKeyAndOrderFront:nil];
        NSTask *task=[NSTask new]; task.executableURL=[NSURL fileURLWithPath:@"/usr/bin/python3"]; task.arguments=@[script,action];
        NSPipe *pipe=[NSPipe pipe]; task.standardOutput=pipe; task.standardError=pipe;
        __block BOOL finished=NO; __block int status=1; __block NSString *message=@"同步失敗";
        dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{
            @try {
                [task launch]; NSData *data=[pipe.fileHandleForReading readDataToEndOfFile]; [task waitUntilExit];
                message=[[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding]?:@"無法讀取結果"; status=task.terminationStatus;
            } @catch(NSException *e) { message=e.reason; }
            dispatch_async(dispatch_get_main_queue(), ^{ finished=YES; });
        });
        while(!finished) [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.1]];
        [panel close]; NSAlert *result=[NSAlert new]; result.messageText=status==0?@"同步完成":@"尚未完成同步"; result.informativeText=message; [result addButtonWithTitle:@"好"]; [result runModal];
        return status;
    }
}
