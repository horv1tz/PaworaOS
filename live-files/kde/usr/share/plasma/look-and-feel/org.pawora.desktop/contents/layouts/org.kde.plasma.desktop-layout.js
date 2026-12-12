// Start from the regular Plasma panel, retaining its tray, clock and application menu.
loadTemplate("org.kde.plasma.desktop.defaultPanel");
for (const panel of panels()) {
    panel.location = "bottom";
    panel.height = 44;
    panel.floating = true;
    for (const widget of panel.widgets()) {
        if (widget.type === "org.kde.plasma.kickoff") {
            widget.currentConfigGroup = ["General"];
            widget.writeConfig("icon", "pawora-paw");
        }
        if (widget.type === "org.kde.plasma.icontasks") {
            widget.currentConfigGroup = ["General"];
            widget.writeConfig("launchers", ["applications:calamares.desktop", "applications:org.kde.dolphin.desktop", "applications:firefox.desktop", "applications:org.kde.konsole.desktop"]);
        }
    }
}
