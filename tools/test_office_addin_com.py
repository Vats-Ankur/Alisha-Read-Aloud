"""Call the Word/Outlook add-in through COM exactly like Office does, outside Office.

Office loads the add-in in-process, queries IDTExtensibility2 and IRibbonExtensibility, and
calls them through their native vtables. A wrong interface declaration crashes Office (and
gets the add-in disabled), so this check runs the same calls in a throwaway process.

    .venv\\Scripts\\python.exe tools\\test_office_addin_com.py      (after tools\\register_windows.ps1)
"""

import sys

import comtypes
import comtypes.client
from comtypes.automation import IDispatch

ADDIN_TLB = r"C:\Program Files\Common Files\DESIGNER\MSADDNDR.OLB"
# The Office type library (registered by every Office install): Microsoft Office 16.0 Object Library.
MSO = ("{2DF8D04C-5BFA-101B-BDE5-00AA0044DE52}", 2, 8)
PROGID = "ReadAloud.OfficeAddin"


def main() -> int:
    ext = comtypes.client.GetModule(ADDIN_TLB)
    mso = comtypes.client.GetModule(MSO)
    addin = comtypes.client.CreateObject(PROGID, interface=ext._IDTExtensibility2)
    print("created", PROGID)

    # Office passes its Application object; any IDispatch with a Name works for OnConnection.
    word = comtypes.client.CreateObject("Scripting.Dictionary", interface=IDispatch)
    addin.OnConnection(word, 0, None, [])
    print("OnConnection ok")
    addin.OnAddInsUpdate([])
    addin.OnStartupComplete([])
    print("OnAddInsUpdate / OnStartupComplete ok")

    ribbon = addin.QueryInterface(mso.IRibbonExtensibility)
    for ribbon_id in ("Microsoft.Word.Document", "Microsoft.Outlook.Explorer",
                      "Microsoft.Outlook.Mail.Read", "Microsoft.Outlook.Mail.Compose", "Microsoft.Excel.Workbook"):
        xml = ribbon.GetCustomUI(ribbon_id)
        print(f"GetCustomUI({ribbon_id}): {len(xml or '')} characters")

    # Ribbon callbacks are called by name through IDispatch.
    disp = addin.QueryInterface(IDispatch)
    picture = disp.GetIDsOfNames("GetIcon")
    print("GetIcon dispid", picture)

    addin.OnBeginShutdown([])
    addin.OnDisconnection(1, [])
    print("ALL OFFICE CALLS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
