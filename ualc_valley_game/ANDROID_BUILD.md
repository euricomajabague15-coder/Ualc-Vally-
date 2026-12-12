# Making the UALC Valley Android app (APK)

The APK cannot be built on a phone, and it was not built for you here. These are the easiest ways.

## Way 1 - free, nothing to install (GitHub)
1. Create a free account at github.com and make a new repository.
2. Upload ALL files from this folder to it (keep the folders, including `.github/workflows/android.yml`).
3. Open the **Actions** tab -> **Build Android APK** -> **Run workflow**.
4. After 20-40 minutes, open the finished run and download **ualc-valley-apk**. Unzip it, send the `.apk` to
   your phone and open it (allow "install unknown apps" when asked).

## Way 2 - on a Linux computer (or Windows with WSL / Ubuntu)
    sudo apt install -y git zip unzip openjdk-17-jdk python3-pip autoconf libtool pkg-config zlib1g-dev \
         libncurses5-dev libtinfo5 cmake libffi-dev libssl-dev
    pip install buildozer cython==0.29.36
    buildozer android debug          # first run downloads the Android tools; the APK appears in ./bin

## Way 3 - no APK, run in the phone browser
    pip install pygbag
    pygbag .            # then open http://localhost:8000 on the phone (same Wi-Fi) or upload build/web to a web host

Notes
* Progress is saved in the app's own storage; "Load CSV" opens the phone's file chooser.
* This setup was written but could not be tested here. If the build stops with an error, send me the last
  lines of the log and I will fix the settings.
