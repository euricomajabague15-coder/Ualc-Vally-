[app]
title = UALC Valley
package.name = ualcvalley
package.domain = org.ualc
source.dir = .
icon.filename = %(source.dir)s/icon.png
icon.adaptive_foreground.filename = %(source.dir)s/icon_fg.png
icon.adaptive_background.filename = %(source.dir)s/icon_bg.png
presplash.filename = %(source.dir)s/presplash.png
android.presplash_color = #FFFFFF
source.include_exts = py,png,json,csv,txt
source.include_patterns = ualc_valley/maps/*
source.exclude_dirs = tools, .github, bin, .buildozer, __pycache__
version = 1.0
requirements = python3==3.11.5,hostpython3==3.11.5,pygame==2.6.1,plyer,pyjnius,android
orientation = landscape
fullscreen = 1
android.permissions = READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 24
android.archs = arm64-v8a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
