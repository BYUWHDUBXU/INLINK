Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
strDir = fso.GetParentFolderName(WScript.ScriptFullName)
strPythonW = WshShell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Python\bin\pythonw.exe"
strScript = strDir & "\inlink.py"

If fso.FileExists(strPythonW) Then
    WshShell.Run """" & strPythonW & """ """ & strScript & """", 0, False
Else
    WshShell.Run "pythonw """ & strScript & """", 0, False
End If
