"""Open one DOCX in a new, hidden Word instance (COM, DispatchEx) and save it as PDF.

Mirrors scripts/word_pdf.py (Mac): open without conversions or a recent-files entry, refuse a document that loads
with no paragraphs, save as PDF, close without saving. Macros are forced off; a dummy password makes an encrypted
file fail instead of prompting. Usage: python word_export.py <in.docx> <out.pdf>
"""

import os
import sys

import pythoncom
import win32com.client
import win32gui
import win32process


def main() -> int:
    src, out = sys.argv[1], sys.argv[2]
    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")  # always a new WINWORD.EXE
    code = 0
    try:
        # Name this instance's window, then report its process id: the supervisor tracks and kills exactly this
        # WINWORD.EXE and never the endpoint's own Word processes in the same session.
        caption = f"ndb-bombs-{os.getpid()}"
        word.Caption = caption
        hwnd = win32gui.FindWindow("OpusApp", caption)
        if hwnd:
            print(f"WORDPID {win32process.GetWindowThreadProcessId(hwnd)[1]}", flush=True)
        word.Visible = False
        word.DisplayAlerts = 0  # wdAlertsNone
        word.AutomationSecurity = 3  # msoAutomationSecurityForceDisable
        word.ScreenUpdating = False
        try:
            word.Options.CheckSpellingAsYouType = False
            word.Options.CheckGrammarAsYouType = False
        except Exception:  # noqa: BLE001 - best effort, as on the endpoint
            pass
        pw = "ndb-no-password"
        doc = word.Documents.Open(FileName=src, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False,
                                  PasswordDocument=pw, PasswordTemplate=pw, Revert=True, WritePasswordDocument=pw,
                                  WritePasswordTemplate=pw, Format=0, Visible=False, OpenAndRepair=False,
                                  NoEncodingDialog=True)
        if doc is None:
            raise RuntimeError("open produced no document")
        if doc.Paragraphs.Count == 0:
            doc.Close(SaveChanges=0)
            raise RuntimeError("document loaded empty (Word could not read it)")
        doc.SaveAs2(FileName=out, FileFormat=17)  # wdFormatPDF
        doc.Close(SaveChanges=0)
        print("ok", flush=True)
    except Exception as exc:  # noqa: BLE001 - every failure is reported, the supervisor classifies it
        msg = getattr(exc, "excepinfo", None)
        detail = msg[2] if msg and len(msg) > 2 and msg[2] else str(exc)
        print(f"{type(exc).__name__}: {detail}", file=sys.stderr, flush=True)
        code = 1
    finally:
        try:
            word.Quit(SaveChanges=0)
        except Exception:  # noqa: BLE001 - the supervisor kills a Word that will not quit
            pass
    return code


if __name__ == "__main__":
    raise SystemExit(main())
