#!/usr/bin/env python3
"""
Centralized ttk theme and styling for the Container Surveillance Project.
Non-intrusive visual improvements without changing any application logic.
"""

try:
    import tkinter as tk
    from tkinter import ttk
except Exception:
    # Theme is optional if Tkinter is unavailable in some environments
    tk = None
    ttk = None


PALETTE = {
    'primary': '#0D1B2A',      # Deep Navy Blue
    'secondary': '#1B9AAA',    # Teal
    'accent': '#F7931E',       # Bright Orange
    'background': '#F5F5F5',   # Soft Gray
    'text_dark': '#333333',    # Dark Charcoal
    'text_light': '#FFFFFF',   # White
    'muted': '#E6E6E6',
}


def apply_app_theme(root) -> None:
    """Apply a modern, consistent ttk theme to the given root window."""
    if tk is None or ttk is None or root is None:
        return

    # Base window styling
    try:
        root.configure(bg=PALETTE['background'])
    except Exception:
        pass

    style = ttk.Style(master=root)

    # Use a solid, modern base theme
    try:
        style.theme_use('clam')
    except Exception:
        pass

    font_family = 'Segoe UI'
    base_font = (font_family, 10)
    header_font = (font_family, 12, 'bold')
    title_font = (font_family, 14, 'bold')

    # General colors
    bg = PALETTE['background']
    fg = PALETTE['text_dark']
    primary = PALETTE['primary']
    secondary = PALETTE['secondary']
    accent = PALETTE['accent']
    text_light = PALETTE['text_light']

    # Frames
    style.configure('TFrame', background=bg)
    style.configure('App.TFrame', background=bg)

    # Label
    style.configure('TLabel', background=bg, foreground=fg, font=base_font)
    style.configure('Header.TLabel', background=bg, foreground=primary, font=title_font)
    style.configure('Subheader.TLabel', background=bg, foreground=primary, font=header_font)

    # LabelFrame
    style.configure('TLabelframe', background=bg, foreground=primary, relief='groove', borderwidth=1)
    style.configure('TLabelframe.Label', background=bg, foreground=primary, font=header_font)

    # Buttons
    style.configure('TButton', font=base_font, padding=(10, 6), background=secondary, foreground=text_light)
    style.map(
        'TButton',
        background=[('active', '#158a95'), ('pressed', '#137b85'), ('disabled', '#9ccfd4')],
        foreground=[('disabled', '#eeeeee')]
    )

    # Accent button variant (if needed)
    style.configure('Accent.TButton', background=accent, foreground=text_light)
    style.map('Accent.TButton', background=[('active', '#df7f0b'), ('pressed', '#c46f08')])

    # Entries
    style.configure('TEntry', padding=(8, 6), relief='flat', borderwidth=1, fieldbackground='#FFFFFF', foreground=fg)
    style.map('TEntry', fieldbackground=[('disabled', '#DDDDDD'), ('focus', '#FFFFFF')])

    # Comboboxes & Radiobuttons
    style.configure('TCombobox', padding=(6, 4), foreground=fg)
    style.configure('TRadiobutton', background=bg, foreground=fg, font=base_font)

    # Notebook/Tabs (not used broadly, but keep consistent)
    style.configure('TNotebook', background=bg)
    style.configure('TNotebook.Tab', padding=(12, 6), font=base_font)

    # Treeview
    style.configure(
        'Treeview',
        background='#FFFFFF',
        fieldbackground='#FFFFFF',
        foreground=fg,
        rowheight=24,
        font=base_font,
        borderwidth=0,
    )
    style.configure('Treeview.Heading', background=primary, foreground=text_light, font=header_font)
    style.map('Treeview.Heading', background=[('active', primary)])

    # Scrollbar
    style.configure('Vertical.TScrollbar', gripcount=0, background=bg, darkcolor=bg, lightcolor=bg, troughcolor='#DDDDDD', bordercolor=bg, arrowcolor=fg)
    style.configure('Horizontal.TScrollbar', gripcount=0, background=bg, darkcolor=bg, lightcolor=bg, troughcolor='#DDDDDD', bordercolor=bg, arrowcolor=fg)

    # Special dark areas for video display labels/frames
    style.configure('Video.TFrame', background='#000000')
    style.configure('Video.TLabel', background='#000000', foreground=text_light)

    # Status label subtle style
    style.configure('Status.TLabel', background=bg, foreground=fg, font=(font_family, 10))

    # Provide a subtle relief/shadow by padding on common containers
    style.configure('Card.TFrame', background='#FFFFFF', relief='groove', borderwidth=1)

    # Return silently
    return


