# Use it from your phone

Your phone can ask TerpPilot for things from the sofa: talk or type there, see each step, and read what came of it. The PC does the work, and the PC alone takes your yes.

There is no app to install and no server in between. The phone opens a page that comes from your own PC, over your own network. It is off until you switch it on.

## Switch it on and pair a phone

1. In TerpPilot, open **Settings** and switch on **Use it from your phone**.
2. If Windows asks whether Python may use the network, read [the next part](#what-windows-firewall-asks) first.
3. Press **Pair a phone**. You see a QR code, an address and a code of ten characters. They are good for two minutes and for one phone.
4. Point the phone's camera at the QR code. Or type the address into the phone's browser, with `https://` in front, and then the code.
5. The phone warns you that it cannot check this PC. That is expected, because your PC made its certificate itself. Go on: **Advanced** and then **Proceed** in Chrome, **Show Details** and then **visit this website** in Safari. Your browser's words may differ a little.
6. Give the phone a name. It then shows three digits, and the bar on the PC asks you with a number too. Press **Allow** only if both numbers are the same. A spoken yes does not count here, and after five minutes without an answer it is a no.

You can pair up to five phones. To take one out, press **Remove** beside it in the settings. It is out at that moment, and what it asked for ends. A phone that has not been used for 30 days has to be paired again.

**To be sure that the page is really your PC's,** open **more** below the switch. It shows the SHA-256 fingerprint of the certificate. The phone's browser shows the fingerprint of the page in its certificate details, and the two have to be the same.

## What Windows' firewall asks

The first time, Windows may ask whether **Python** may communicate on your networks. TerpPilot runs in Python, so that is the name it shows. Tick **private networks** only, leave public networks alone, and allow it. If you say no, everything else goes on working, but no phone can reach the PC.

If you said no by accident: open **Windows Security**, **Firewall & network protection**, **Allow an app through firewall**, and tick **Private** beside Python. Your home network has to be a private one for Windows as well: **Settings**, **Network & internet**, your network, **Private network**. Never do that in a café or a hotel.

TerpPilot changes nothing about the firewall itself, and you never have to switch it off.

## What a phone can do

- **Ask for something**, as if you had typed it on the PC. It gets in line behind what you are doing there, and waits while you dictate. One request from a phone runs at a time.
- **Talk**, when this PC has a speech model of its own. The sound goes to the PC and is written down there. It never goes to a speech service or to a speech server that you chose for yourself. Without such a model, use the microphone on the phone's keyboard.
- **See its own steps and results.** Passwords, keys and card numbers that are recognized as such are left out.
- **Stop what it asked for.** What you started on the PC goes on.
- **Say no** to a question that its own request brought up.
- **Get a picture of the window in front**, once, each time somebody presses the button for it. It is not stored on the PC. Password managers, everything on your [private list](PRIVACY.md#apps-and-sites-it-leaves-alone) and TerpPilot's own windows are not shown.

## What it cannot do

- **It can never say yes.** Whatever [needs your yes](SAFETY.md#what-needs-your-yes) is asked on the PC, and has to be answered there. "Yes" from a phone is not taken, however it is put.
- Nothing works while the PC is locked.
- It sees no settings, no history, nothing that you do on the PC yourself, and no questions of other programs.
- It cannot end a call, change how TerpPilot listens, or tell it that you have done your part: "hold on", "I'm back" and "done" belong to the PC.
- It cannot give TerpPilot the private address of a calendar.

## What it does not protect from

- **Whoever has the phone can give orders.** The page asks for no password. Lock your phone, and remove one that you lost or gave away. Your yes is still needed for everything on the list, but opening, clicking, typing and reading are not on it.
- **A picture shows what is there.** What is private and stands in an ordinary window is in the picture, so put the apps and sites that nobody should see on the private list first.
- **The first visit.** The phone cannot know by itself that it reached your PC and not another one that pretends to be. Compare the fingerprint if you do not trust your network. Somebody else's phone cannot get in without the code and your click.
- **What it asks for goes where your own words go:** to the brain that you chose, and in the log on this PC. [PRIVACY.md](PRIVACY.md) has the table.

## When it does not work

- **The page does not open.** Is TerpPilot running, and the switch on? Are both on the same network? Phones like to go back to mobile data, so look for the Wi-Fi sign.
- **Same Wi-Fi, still nothing.** Guest networks, and some routers, keep devices apart from each other. Use the normal network. Then look at [the firewall](#what-windows-firewall-asks).
- **A VPN** on the phone or on the PC may lead past your home network. Switch it off for a moment, or let it allow the local network.
- **"This PC is not in a home network right now"** in the settings: it only listens at an address of a private network, such as 192.168.x.x. It looks again every ten seconds.
- **"Another program has port 47625":** close that program. TerpPilot tries again by itself.
- **It worked yesterday.** Your router may have given the PC another address. The settings show the new one. Pair the phone again there, and accept the new certificate. If your router can keep one address for the PC, that does not happen again.
- **"cryptography is missing":** close TerpPilot and run `.\install.cmd -Keep`.
- **It heard nothing, or there is no button to talk:** this PC has no speech model of its own right now. Type, or use the microphone on the phone's keyboard.

## Switch it off

The same switch closes the door, ends what a phone asked for, and forgets every phone and the certificate. "Delete everything" forgets the phones as well.
