# Fixed script. The request arrives as base64 JSON and is only ever used as data.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$request = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('@REQUEST@')) | ConvertFrom-Json

function Answer($value) {
  $json = $value | ConvertTo-Json -Compress -Depth 4
  [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($json))
}

$code = @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")] class DeviceEnumerator {}

[ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IDeviceEnumerator {
  [PreserveSig] int _EnumAudioEndpoints();
  [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, out IDevice device);
}
[ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IDevice {
  [PreserveSig] int Activate(ref Guid id, int context, IntPtr args, [MarshalAs(UnmanagedType.IUnknown)] out object result);
}
[ComImport, Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IEndpointVolume {
  [PreserveSig] int _Register(); [PreserveSig] int _Unregister(); [PreserveSig] int _Channels(); [PreserveSig] int _SetLevel();
  [PreserveSig] int Set(float level, ref Guid source);
  [PreserveSig] int _GetLevel();
  [PreserveSig] int Get(out float level);
  [PreserveSig] int _C1(); [PreserveSig] int _C2(); [PreserveSig] int _C3(); [PreserveSig] int _C4();
  [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool muted, ref Guid source);
  [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool muted);
}
[ComImport, Guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISessionManager {
  [PreserveSig] int _GetControl(); [PreserveSig] int _GetVolume();
  [PreserveSig] int GetSessionEnumerator(out ISessionEnumerator sessions);
}
[ComImport, Guid("E2F5BB11-0570-40CA-ACDD-3AA01277DEE8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISessionEnumerator {
  [PreserveSig] int GetCount(out int count);
  [PreserveSig] int GetSession(int index, [MarshalAs(UnmanagedType.IUnknown)] out object session);
}
[ComImport, Guid("BFB7FF88-7239-4FC9-8FA2-07C950BE9C6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISession {
  [PreserveSig] int GetState(out int state);
  [PreserveSig] int _S1(); [PreserveSig] int _S2(); [PreserveSig] int _S3(); [PreserveSig] int _S4(); [PreserveSig] int _S5();
  [PreserveSig] int _S6(); [PreserveSig] int _S7(); [PreserveSig] int _S8(); [PreserveSig] int _S9(); [PreserveSig] int _S10();
  [PreserveSig] int GetProcessId(out uint id);
  [PreserveSig] int IsSystemSounds();
}
[ComImport, Guid("87CE5498-68D6-44E5-9215-6DA47EF883D8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface ISimpleVolume {
  [PreserveSig] int Set(float level, ref Guid source);
  [PreserveSig] int Get(out float level);
  [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool muted, ref Guid source);
  [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool muted);
}

// One volume: of the whole system, or of one session of an app.
public class Volume {
  public string Name;
  internal IEndpointVolume Endpoint;
  internal ISimpleVolume Session;
  static Guid none = Guid.Empty;
  static void Check(int result) { Marshal.ThrowExceptionForHR(result); }

  public int Percent {
    get { float v; Check(Endpoint != null ? Endpoint.Get(out v) : Session.Get(out v)); return (int)Math.Round(v * 100); }
    set { float v = value / 100f; Check(Endpoint != null ? Endpoint.Set(v, ref none) : Session.Set(v, ref none)); }
  }
  public bool Muted {
    get { bool m; Check(Endpoint != null ? Endpoint.GetMute(out m) : Session.GetMute(out m)); return m; }
    set { Check(Endpoint != null ? Endpoint.SetMute(value, ref none) : Session.SetMute(value, ref none)); }
  }

  static object Activate(string id) {
    IDevice device; object result; Guid guid = new Guid(id);
    Check(((IDeviceEnumerator)new DeviceEnumerator()).GetDefaultAudioEndpoint(0, 1, out device));
    Check(device.Activate(ref guid, 23, IntPtr.Zero, out result));
    return result;
  }
  public static Volume Master() {
    return new Volume { Name = "", Endpoint = (IEndpointVolume)Activate("5CDF2C82-841E-4546-9722-0CF74078229A") };
  }
  public static List<Volume> Apps() {
    List<Volume> found = new List<Volume>(); ISessionEnumerator sessions; int count;
    Check(((ISessionManager)Activate("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")).GetSessionEnumerator(out sessions));
    Check(sessions.GetCount(out count));
    for (int i = 0; i < count; i++) {
      object item; int state; uint id;
      if (sessions.GetSession(i, out item) != 0) continue;
      ISession session = (ISession)item;
      if (session.GetState(out state) != 0 || state == 2 || session.IsSystemSounds() == 0) continue;
      session.GetProcessId(out id);
      try {
        string name = System.Diagnostics.Process.GetProcessById((int)id).ProcessName;
        if (id != 0) found.Add(new Volume { Name = name, Session = (ISimpleVolume)item });
      } catch (ArgumentException) {}
    }
    return found;
  }
}
public static class Screen {
  [DllImport("user32.dll", SetLastError = true)] public static extern bool LockWorkStation();
}
'@

$null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$null = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime]
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($operation, $type) {
  $task = $asTask.MakeGenericMethod($type).Invoke($null, @($operation))
  if (-not $task.Wait(5000)) { throw 'timeout' }
  $task.Result
}
function Manager {
  $type = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]
  Await ($type::RequestAsync()) $type
}
function Playing($session) { "$($session.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing' }

switch ($request.op) {
  'status' {
    Add-Type -TypeDefinition $code
    $volume = $null; $apps = @()
    # A computer without speakers can still play and pause.
    try {
      $master = [Volume]::Master()
      $volume = @{ percent = $master.Percent; muted = $master.Muted }
      $apps = @([Volume]::Apps() | ForEach-Object { @{ name = $_.Name; percent = $_.Percent; muted = $_.Muted } })
    } catch {}
    $media = @()
    foreach ($session in (Manager).GetSessions()) {
      $title = ''; $artist = ''
      try {
        $info = Await ($session.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
        $title = "$($info.Title)"; $artist = "$($info.Artist)"
      } catch {}
      $media += @{ app = $session.SourceAppUserModelId; playing = (Playing $session); title = $title; artist = $artist }
    }
    Answer @{ volume = $volume; apps = $apps; media = $media }
  }
  'volume' {
    Add-Type -TypeDefinition $code
    $targets = if ($request.app) { @([Volume]::Apps() | Where-Object { $_.Name -eq $request.app }) } else { @([Volume]::Master()) }
    if (-not $targets) { Answer @{ error = 'no_app' }; break }
    foreach ($target in $targets) {
      $now = $target.Percent
      switch ($request.action) {
        'set' { $target.Percent = [Math]::Min($request.percent, $request.max) }
        'up' { $target.Percent = [Math]::Max($now, [Math]::Min($now + $request.percent, $request.max)) }
        'down' { $target.Percent = [Math]::Max($now - $request.percent, 0) }
        'mute' { $target.Muted = $true }
        'unmute' { $target.Muted = $false }
      }
      # Whoever asks for a volume wants to hear it.
      if ($request.action -eq 'up' -or ($request.action -eq 'set' -and $request.percent -gt 0)) { $target.Muted = $false }
    }
    Answer @{ before = $now; percent = $targets[0].Percent; muted = $targets[0].Muted }
  }
  'media' {
    $manager = Manager
    $sessions = @($manager.GetSessions())
    if ($request.app) {
      $session = $sessions | Where-Object { $_.SourceAppUserModelId -eq $request.app } | Select-Object -First 1
    } else {
      # The app Windows considers current, unless it is silent while another one plays.
      $session = $manager.GetCurrentSession()
      if ($request.action -ne 'play' -and -not ($session -and (Playing $session))) {
        $other = $sessions | Where-Object { Playing $_ } | Select-Object -First 1
        if ($other) { $session = $other }
      }
    }
    if (-not $session) { Answer @{ error = 'no_media' }; break }
    $was = Playing $session
    $done = $true
    if (-not (($request.action -eq 'play' -and $was) -or ($request.action -eq 'pause' -and -not $was))) {
      $operation = switch ($request.action) {
        'play' { $session.TryPlayAsync() }
        'pause' { $session.TryPauseAsync() }
        'next' { $session.TrySkipNextAsync() }
        'previous' { $session.TrySkipPreviousAsync() }
      }
      $done = Await $operation ([bool])
    }
    Answer @{ app = $session.SourceAppUserModelId; was_playing = $was; done = $done }
  }
  'search' {
    # The only address this script can open: a YouTube search, with the words percent-encoded.
    if ($request.url -cnotmatch '\Ahttps://www\.youtube\.com/results\?search_query=[A-Za-z0-9%._~-]{1,1200}\z') { throw 'address not allowed' }
    Start-Process $request.url
    Answer @{ done = $true }
  }
  'lock' {
    Add-Type -TypeDefinition $code
    Answer @{ done = [Screen]::LockWorkStation() }
  }
}
