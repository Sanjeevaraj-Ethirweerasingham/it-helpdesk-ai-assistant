"""Generate the synthetic incident dataset (fixed seed, no real data).

Every row carries the id of the phrasing it came from. The train/test split keeps
all variants of one phrasing on the same side, so the test score is not inflated by
near-duplicates.
"""

import csv
import random
from pathlib import Path

SLOTS = {
    "site": ["Colombo office", "Kandy branch", "Galle branch", "head office", "warehouse", "second floor"],
    "when": ["since this morning", "since yesterday", "after lunch", "for the last hour", "since the weekend", "today"],
    "impact": ["", " This is urgent.", " A client meeting starts soon.", " Several people are affected.", " Not urgent.", " Please help."],
    "app": ["payroll system", "CRM", "finance dashboard", "inventory app", "HR portal", "reporting tool"],
    "device": ["laptop", "desktop", "workstation", "office computer"],
}

TEMPLATES = {
    "network": [
        "VPN will not connect {when}.{impact}",
        "The wifi keeps dropping at the {site} {when}.{impact}",
        "Internet is very slow at the {site} {when}.{impact}",
        "I cannot reach any shared drive from the {site}, the network seems down.{impact}",
        "VPN connection drops every few minutes when working from home.{impact}",
        "No network connection on the wired port at my desk in the {site}.{impact}",
        "Video calls freeze because the connection is unstable at the {site}.{impact}",
        "DNS lookups are failing at the {site} {when}.{impact}",
        "High packet loss between the {site} and the data centre {when}.{impact}",
        "The {site} has lost internet access completely.{impact}",
        "Wireless signal is weak in the meeting room at the {site}.{impact}",
        "Remote desktop times out because the VPN tunnel is slow {when}.{impact}",
        "Cannot get an IP address when I plug in the network cable.{impact}",
        "Guest wifi is not showing up at the {site} {when}.{impact}",
        "The firewall seems to block our supplier website {when}.{impact}",
        "Network switch at the {site} is offline {when}.{impact}",
        "Browser says no internet but the wifi icon shows connected.{impact}",
        "Latency to the cloud servers is very high from the {site} {when}.{impact}",
        "Connection to the office network fails with a gateway timeout {when}.{impact}",
        "The router at the {site} keeps restarting and everyone loses connection.{impact}",
    ],
    "hardware": [
        "My {device} will not turn on {when}.{impact}",
        "The {device} screen is flickering {when}.{impact}",
        "The printer at the {site} has a paper jam that will not clear.{impact}",
        "Keyboard keys are stuck on my {device}.{impact}",
        "My {device} battery drains within an hour and it gets hot.{impact}",
        "The monitor shows no picture when plugged into my {device}.{impact}",
        "The {device} fan is very loud and it overheats {when}.{impact}",
        "Mouse stopped working on my {device} {when}.{impact}",
        "I dropped my {device} and the screen is cracked.{impact}",
        "The docking station does not detect my monitor {when}.{impact}",
        "The printer at the {site} prints blank pages {when}.{impact}",
        "The {device} makes a clicking noise and the hard drive may be failing.{impact}",
        "The charger for my {device} is broken and it will not charge.{impact}",
        "The projector in the meeting room at the {site} will not turn on.{impact}",
        "The webcam on my {device} shows a black picture {when}.{impact}",
        "The headset microphone is broken and nobody can hear me.{impact}",
        "Water was spilled on my {device} keyboard {when}.{impact}",
        "The barcode scanner at the {site} is broken and will not power on.{impact}",
        "A USB port on my {device} is loose and devices disconnect.{impact}",
        "The {device} shuts down by itself and the power light blinks {when}.{impact}",
    ],
    "software": [
        "The {app} crashes when I open a report {when}.{impact}",
        "The {app} shows an error message when I save {when}.{impact}",
        "Excel freezes when I open a large file {when}.{impact}",
        "The {app} is running very slowly after the latest update.{impact}",
        "Outlook stopped syncing new emails {when}.{impact}",
        "The {app} gives a blank page after the update.{impact}",
        "I need a newer version of the {app} installed.{impact}",
        "The installation of the {app} fails with an error code.{impact}",
        "The {app} shows the wrong totals in the monthly report.{impact}",
        "Teams crashes every time I share a file {when}.{impact}",
        "The {app} export to PDF creates a corrupted file.{impact}",
        "The {app} closes unexpectedly while I am working.{impact}",
        "A Windows update failed and the application will not start.{impact}",
        "The search feature in the {app} returns no results {when}.{impact}",
        "The {app} does not load data and shows an exception {when}.{impact}",
        "The antivirus software reports an update error {when}.{impact}",
        "The licence for the {app} expired and the application will not open.{impact}",
        "The {app} report button does nothing after the new release.{impact}",
        "The browser plugin needed for the {app} is not compatible with the new version.{impact}",
        "The {app} duplicates records every time I save a file.{impact}",
    ],
    "access": [
        "I forgot my password for the {app}.{impact}",
        "My account is locked after too many login attempts {when}.{impact}",
        "I need permission to view the {app}.{impact}",
        "The login code for two factor authentication never arrives.{impact}",
        "A new employee needs an account for the {app}.{impact}",
        "Access denied when I open the shared folder for the {site}.{impact}",
        "My password expired and I cannot sign in {when}.{impact}",
        "Please remove access to the {app} for a staff member who left.{impact}",
        "I changed my phone and the authenticator no longer works for sign in.{impact}",
        "I can log in to the {app} but I do not have permission to approve requests.{impact}",
        "My user account was disabled by mistake {when}.{impact}",
        "I need admin rights on the {app} for a new role.{impact}",
        "The password reset link for the {app} has expired.{impact}",
        "Single sign on rejects my login for the {app} {when}.{impact}",
        "Please add me to the access group for the {app}.{impact}",
        "I am asked to verify my identity again and the login fails {when}.{impact}",
        "A contractor needs temporary access to the {app}.{impact}",
        "My login works for email but the {app} says user not authorised.{impact}",
        "I moved to another team and still have the old permissions in the {app}.{impact}",
        "I cannot sign in to my account from my new phone {when}.{impact}",
    ],
}
VARIANTS = 6


def rows():
    rng = random.Random(42)
    for label, templates in TEMPLATES.items():
        for index, template in enumerate(templates):
            seen = set()
            attempts = 0
            while len(seen) < VARIANTS and attempts < 200:
                attempts += 1
                text = template.format(**{key: rng.choice(values) for key, values in SLOTS.items()})
                if text not in seen:
                    seen.add(text)
                    yield {"text": text, "label": label, "group": f"{label}-{index:02d}"}


def main():
    target = Path(__file__).resolve().parents[1] / "data" / "incidents.csv"
    data = list(rows())
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["text", "label", "group"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    print(f"Wrote {len(data)} synthetic incidents to {target}")


if __name__ == "__main__":
    main()
