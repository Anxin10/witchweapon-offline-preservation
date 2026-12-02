"""Apply the Mac-only offline analytics startup guard to a temporary runtime source."""
from pathlib import Path

def prepare_dvm(source: Path, destination: Path):
    text=source.read_text()
    anchor='bool dvm_call(dvm_method *m, jobj *self, const jvalue *params, jvalue *ret)\n{\n'
    if text.count(anchor)!=1: raise ValueError('Unexpected Husk dvm_call entry; refusing to patch runtime')
    guard='''    /* The original SDK deadlocks during init on the Mac host. This offline port
       does not initialize analytics; gameplay methods still use the original code. */
    if (getenv("TL_OFFLINE_ONLY") && !strcmp(getenv("TL_OFFLINE_ONLY"), "1")
        && !strcmp(m->cls->name, "com/tendcloud/tenddata/TalkingDataGA")
        && !strcmp(m->name, "init") && m->shorty && m->shorty[0] == 'V') {
        if (ret) memset(ret, 0, sizeof(*ret));
        tl_log_line("mac-offline: skipped TalkingData analytics initialization");
        return true;
    }
'''
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(text.replace(anchor,anchor+guard,1))
