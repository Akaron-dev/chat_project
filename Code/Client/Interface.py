from tkinter import *
from tkinter import ttk
from time import *
from socket_client import *
import os
import sys
import pywinstyles

def open_menu():
    chats_canvas.grid_forget()
    Option_button.grid_forget()
    menu_list.grid(column=1, row=1, sticky=(N, W, E, S))
    Chats_button.grid(column=2, row=1, sticky=(E))

def open_chats():
    menu_list.grid_forget()
    Chats_button.grid_forget()
    chats_canvas.grid(column=1, row=1, sticky=(N, W, E, S))
    Option_button.grid(column=2, row=1, sticky=(E))
    chats_canvas.yview_moveto(0)

def open_settings():
    chat_box.grid_forget()
    chat_entry.delete(0, END)
    for child in Options_box.winfo_children():
        child.grid_forget()
    Options_box.grid(column=1, row=2, sticky=(N, W, E, S))
    Settings_box.grid(column=1, row=1, sticky=(N, W, E, S))
    bad_pw.grid_forget()
    good_pw.grid_forget()
    currentpw_entry.delete(0,END)
    newpw_entry.delete(0,END)

def open_add_contact():
    chat_box.grid_forget()
    chat_entry.delete(0, END)
    for child in Options_box.winfo_children():
        child.grid_forget()
    Options_box.grid(column=1, row=2, sticky=(N, S, E, W))
    newcontact_box.grid(column=1, row=1)
    not_filled.grid_forget()
    already_exists.grid_forget()
    no_exist.grid_forget()
    name_entry.delete(0,END)
    uid_entry.delete(0,END)
    uid_entry.focus()

def open_credits():
    chat_box.grid_forget()
    chat_entry.delete(0, END)
    for child in Options_box.winfo_children():
        child.grid_forget()
    Options_box.grid(column=1, row=2, sticky=(N, W, E, S))
    Credits_box.grid(column=1, row=1, sticky=(N, W, E, S))

def open_contacts():
    chat_box.grid_forget()
    chat_entry.delete(0, END)
    for child in Options_box.winfo_children():
        child.grid_forget()
    Options_box.grid(column=1, row=2, sticky=(N, W, E, S))
    for child in contact_editor_frame.winfo_children():
        child.destroy()
    contact_editor_box.grid(column=1, row=1, sticky=(N, W, E, S))
    ttk.Label(contact_editor_frame, text="Contacts:", font=("TkDefault", 16, "bold"), padding=(5,5,5,5), style="Panel.TLabel").grid(column=1, row=1, columnspan=2, sticky=(N, W))
    ttk.Button(contact_editor_frame, text="Save Changes",command=save_usernames, style="save_Button.TButton").grid(column=6, row=1, sticky=(N, E), padx=5, pady=5)
    Contacts = get_open_chats()
    if Contacts == []:
        ttk.Label(contact_editor_frame, text="No contacts yet", font=("TkDefault", 12, "bold"), padding=(5,10,5,5), style="Panel.TLabel").grid(column=1, row=2, columnspan=2, sticky=(N, W))
    for i, user in enumerate(Contacts):
        username = user[0]
        uid = user[1]
        User = ttk.Label(contact_editor_frame, text=uid, font=contact_font, padding=(5,10,2,0), style="Panel.TLabel")
        ttk.Label(contact_editor_frame, text="Username:", font=contact_font, padding=(5,10,2,2), style="Panel.TLabel").grid(column=1, row=i+2, sticky=(W))
        ttk.Label(contact_editor_frame, text="UID:", font=contact_font, padding=(5,10,0,2), style="Panel.TLabel").grid(column=3, row=i+2, sticky=(W))
        Username = ttk.Entry(contact_editor_frame, font=message_font)
        Username.insert(0, username)
        User.grid(column=4, row=i+2, sticky=(W))
        Username.grid(column=2, row=i+2, sticky=(W), pady=10)

def open_confirm_logout():
    chat_box.grid_forget()
    chat_entry.delete(0, END)
    for child in Options_box.winfo_children():
        child.grid_forget()
    Options_box.grid(column=1, row=2, sticky=(N, W, E, S))
    confirm_logout_box.grid(column=1, row=1)

def save_usernames():
    contacts = get_open_chats()
    comp_names = []
    update_username = []
    for child in contact_editor_frame.winfo_children():
            if isinstance(child, ttk.Entry):
                new_username = child.get()
                comp_names.append((new_username))
    for i, user in enumerate(contacts):
        username = user[0]
        uid = user[1]
        if comp_names[i] != username:
            update_username.append((uid, comp_names[i]))
    if update_username != []:
        Username_Changes(update_username)
        open_contacts()

def open_chat(user_tuple):
    global page_number
    page_number = 1
    username, uid = user_tuple
    Options_box.grid_forget()
    chat_box.grid(column=1, row=2, sticky=(N, W, E, S))
    chat_entry.delete(0, END)
    chat_username.set(username)
    open_chat_uid.set(uid)
    message_canvas.configure(state="normal")
    message_canvas.delete("1.0", END)
    message_canvas.configure(state="disabled")
    ttk.Label(chat_box, textvariable=chat_username, font=user_font).grid(column=1, row=1, sticky=(N, W, E, S))
    if user_tuple in get_chats_if():
        load_messages_if(uid, page_number)
    chat_entry.grid(column=1, row=3, columnspan=3, sticky=(W, E))
    send_button.grid(column=4, row=3, columnspan=2, sticky=(W, E))
    omb.grid(column=3, row=1, sticky=(E), padx=2, pady=2)
    nmb.grid(column=4, row=1, columnspan=2, sticky=(E), padx=2, pady=2)
    chat_entry.focus()

def build_chats() :
    open_chats = get_open_chats()
    for i, user in enumerate(open_chats):
        username = user[0]
        uid = user[1]
        chat1 = ttk.Button(chat_list, text=username, command=lambda c=user: open_chat(c), style="Chat_Button.TButton")
        chat1.grid(column=1, row=i+2, sticky=(W))
    global chats_number
    chats_number = len(open_chats)

def load_messages_if(chat_uid, page):
    global max_page
    global last_message
    global last_message_time
    last_message = None
    last_message_time = None
    max_page = False
    total_msg = total_messages(chat_uid)+1
    last_msg = total_msg - (page - 1) * 60
    first_msg = last_msg - 59
    if first_msg <= 1:
        first_msg = 1
        max_page = True
        if last_msg > total_msg:
            last_msg = total_msg
        else:
            last_msg = 60
    if last_msg > total_msg:
        last_msg = total_msg
        first_msg = total_msg - 61
    messages_render = load_messages(chat_uid, first_msg, last_msg)
    message_canvas.configure(state="normal")
    message_canvas.delete("1.0", END)
    for i, msg in enumerate(messages_render) :
        text ,uid ,time = msg
        real_time = strftime('%H:%M %d.%m.%Y', localtime(float(time)))
        if uid == own_username.get() : 
            if last_message == 0:
                if last_message_time is not None and float(time) - float(last_message_time) < 180:
                    message_canvas.delete("end-2c linestart", "end-1c")
                message_canvas.insert(END, f"{text}\n", "you_msg")
                message_canvas.insert(END, f"{real_time}\n", "you_time")
                last_message_time = time
            else:
                message_canvas.insert(END, f"You\n", "you_header")
                message_canvas.insert(END, f"{text}\n", "you_msg")
                message_canvas.insert(END, f"{real_time}\n", "you_time")
                last_message_time = time
                last_message = 0

        else :
            if last_message == 1:
                if last_message_time is not None and float(time) - float(last_message_time) < 180:
                    message_canvas.delete("end-2c linestart", "end-1c")
                message_canvas.insert(END, f"{text}\n", "other_msg")
                message_canvas.insert(END, f"{real_time}\n", "other_time")
                last_message_time = time
            else:
                message_canvas.insert(END, f"{chat_username.get()}\n", "other_header")
                message_canvas.insert(END, f"{text}\n", "other_msg")
                message_canvas.insert(END, f"{real_time}\n", "other_time")
                last_message_time = time
                last_message = 1
    message_canvas.configure(state="disabled")
    message_canvas.see(END)

def load_new_message_if(message):
    global last_message
    global last_message_time
    message_canvas.configure(state="normal")
    text ,uid ,time = message
    real_time = strftime('%H:%M %d.%m.%Y', localtime(float(time)))
    if uid == own_username.get() : 
        if last_message == 0:
            if last_message_time is not None and float(time) - float(last_message_time) < 180:
                message_canvas.delete("end-2c linestart", "end-1c")
            message_canvas.insert(END, f"{text}\n", "you_msg")
            message_canvas.insert(END, f"{real_time}\n", "you_time")
            last_message_time = time
        else:
            message_canvas.insert(END, f"You\n", "you_header")
            message_canvas.insert(END, f"{text}\n", "you_msg")
            message_canvas.insert(END, f"{real_time}\n", "you_time")
            last_message_time = time
            last_message = 0
    else :
        if last_message == 1:
            if last_message_time is not None and float(time) - float(last_message_time) < 180:
                message_canvas.delete("end-2c linestart", "end-1c")
            message_canvas.insert(END, f"{text}\n", "other_msg")
            message_canvas.insert(END, f"{real_time}\n", "other_time")
            last_message_time = time
        else:
            message_canvas.insert(END, f"{chat_username.get()}\n", "other_header")
            message_canvas.insert(END, f"{text}\n", "other_msg")
            message_canvas.insert(END, f"{real_time}\n", "other_time")
            last_message_time = time
            last_message = 1
    
    message_canvas.configure(state="disabled")
    message_canvas.see(END)

def check_login_if(own_uid, own_password):
    attempts = 0
    login_status = check_login(own_uid, own_password)
    if login_status == 1 :
        login_frame.grid_forget()
        load_styles()
        apply_styles()
        activate_themes()
        activate_bg()
        mainframe.grid(column=0, row=0, sticky=(N, W, E, S))      
        chat_box.grid(column=1, row=2, sticky=(N, W, E, S)) 
        own_username.set(own_uid)
        own_userstring.set("Logged in as: " + own_uid)
        login_entry.delete(0, END)
        password_entry.delete(0, END)
        build_chats()
        root.bind('<Return>', lambda event: send_message_if(chat_entry.get(),open_chat_uid.get()))
        logged_in_as = ttk.Label(mainframe, textvariable=own_userstring, font=user_font, padding=(0,0,0,5), style="Main.TLabel")
        logged_in_as.grid(column=1, row=1, sticky=(W))
        bad_login.grid_forget()
    elif attempts < 1:
        bad_login.grid(column=0, row=6, columnspan=2)
        attempts += 1

def logout_if():
    global page_number
    global chats_number
    page_number = 1
    chats_number = None
    logout()
    mainframe.grid_forget()
    login_frame.grid(column=0, row=0, sticky=(N, W, E, S))
    own_username.set("")
    own_userstring.set("")
    chat_username.set("")
    open_chat_uid.set("")
    not_filled.grid_forget()
    already_exists.grid_forget()
    no_exist.grid_forget()
    name_entry.delete(0,END)
    uid_entry.delete(0,END)
    chat_entry.delete(0, END)
    currentpw_entry.delete(0,END)
    newpw_entry.delete(0,END)
    Options_box.grid_forget()
    clear_styles()
    root.bind('<Return>', lambda event: login_button.invoke())
    for child in chat_list.winfo_children():
        if isinstance(child, ttk.Button):
            child.destroy()
    message_canvas.configure(state="normal")
    message_canvas.delete("1.0", END)
    message_canvas.configure(state="disabled")
    open_chats()
    login_entry.focus()

def sign_up_if(new_password, invite_code):
    attempts = 0
    if new_password == "" or invite_code == "" :
        bad_invite.grid_forget()
        no_cridentials.grid(column=0,row=8, columnspan=2)
        return
    signup_status = sign_up(new_password, invite_code)
    if signup_status == 1 :
        login_entry.delete(0, END)
        login_entry.insert(0, str(get_last_created_uid()))
        text_box.grid(row=3,column=0)
        text_box.state(["!readonly"])
        text_box.delete(0,END)
        text_box.insert(0,"UID: " + str(get_last_created_uid()))
        text_box.state(["readonly"])
        signup_window.grid_forget()
        success_window.grid(column=0, row=0)
        npassword_entry.delete(0,END)
        invite_entry.delete(0,END)
        
    elif signup_status == 2 and attempts < 1:
        no_cridentials.grid_forget()
        bad_invite.grid(column=0,row=8, columnspan=2)
        attempts += 1

def finish_signup():
        success_window.grid_forget()
        root.bind('<Return>', lambda event: login_button.invoke())
        login_window.grid(column=0, row=0)

def tosignup():
    login_window.grid_forget()
    signup_window.grid(column=0, row=0)
    login_entry.delete(0, END)
    password_entry.delete(0, END)
    invite_entry.focus()
    bad_invite.grid_forget()
    no_cridentials.grid_forget()
    root.bind('<Return>', lambda event: signup_button.invoke())

def tologin():
    signup_window.grid_forget()
    login_window.grid(column=0, row=0)
    bad_login.grid_forget()
    npassword_entry.delete(0,END)
    invite_entry.delete(0,END)
    login_entry.focus()
    root.bind('<Return>', lambda event: login_button.invoke())

def send_message_if(outgoing_message, recipient):
    if chat_entry.get() == "" or open_chat_uid.get() == "" :
        chat_entry.focus()
        return
    else :
        send_message(outgoing_message, recipient)
        chat_entry.delete(0,END)
        chat_entry.focus()

def add_contact_if(uid, Nickname):
    attempts = 0
    if uid == "" or Nickname == "" :
        not_filled.grid_forget()
        already_exists.grid_forget()
        no_exist.grid_forget()
        not_filled.grid(column=1, row=8, columnspan=2)
        return
    add_status = add_contact(uid, Nickname)
    if add_status == 1 :
        global chats_number
        user = (Nickname,uid)
        not_filled.grid_forget()
        already_exists.grid_forget()
        no_exist.grid_forget()
        open_chat(user)
        username = Nickname
        chat1 = ttk.Button(chat_list, text=username, command=lambda c=user: open_chat(c), style="Chat_Button.TButton")
        chat1.grid(column=1, row=chats_number+2, sticky=(W))
        name_entry.delete(0,END)
        uid_entry.delete(0,END)
        open_chats()
        chats_number += 1
    elif add_status == 2 and attempts < 1:
        not_filled.grid_forget()
        no_exist.grid_forget()
        already_exists.grid(column=1, row=8, columnspan=2)
    elif add_status == 3 :
        not_filled.grid_forget()
        already_exists.grid_forget()
        no_exist.grid_forget()
        no_exist.grid(column=1, row=8, columnspan=2)

def next_page():
    global page_number
    if page_number > 1:
        page_number -= 1
        load_messages_if(open_chat_uid.get(), page_number)

def previous_page():
    global page_number
    global max_page
    if max_page is False:
        page_number += 1
        load_messages_if(open_chat_uid.get(), page_number)

def close_logout():
    confirm_logout_box.grid_forget()

def on_mousewheel(event):
    if event.delta == 0:
        return
    step = -1 if event.delta > 0 else 1
    widget = event.widget
    while widget is not None:
        if widget in (chats_canvas, contact_editor_canvas):
            if widget.yview() != (0.0, 1.0):
                widget.yview_scroll(step, "units")
            return
        widget = getattr(widget, "master", None)

def on_msg_font_select(event):
    chosen_font = current_font.get()
    message_canvas.tag_configure("other_msg", justify="left", lmargin1=6, lmargin2=6, rmargin=120, font=(chosen_font, current_text_size.get()), foreground=current_other_msg_color.get(), spacing1=2)
    message_canvas.tag_configure("you_msg", justify="right", lmargin1=120, lmargin2=120, rmargin=6, font=(chosen_font, current_text_size.get()), foreground=current_own_msg_color.get(), spacing1=2)
    save_style("font", chosen_font)
    dropdown_msg_font.selection_clear()
    event.widget.master.focus()

def on_own_msg_color_select(event):
    chosen_color = current_own_msg_color.get()
    message_canvas.tag_configure("you_msg", justify="right", lmargin1=120, lmargin2=120, rmargin=6, font=(current_font.get(), current_text_size.get()), foreground=chosen_color, spacing1=2)
    save_style("own_msg_color", chosen_color)
    dropdown_msg_color.selection_clear()
    event.widget.master.focus()

def on_other_msg_color_select(event):
    chosen_color = current_other_msg_color.get()
    message_canvas.tag_configure("other_msg", justify="left", lmargin1=6, lmargin2=6, rmargin=120, font=(current_font.get(), current_text_size.get()), foreground=chosen_color, spacing1=2)
    save_style("other_msg_color", chosen_color)
    dropdown_other_color.selection_clear()
    event.widget.master.focus()

def on_own_username_color_select(event):
    chosen_color = current_own_username_color.get()
    message_canvas.tag_configure("you_header", justify="right", rmargin=6, font=("TkDefaultFont", 12, "bold"), foreground=chosen_color, spacing1=10)
    save_style("own_username_color", chosen_color)
    dropdown_username_color.selection_clear()
    event.widget.master.focus()

def on_other_username_color_select(event):
    chosen_color = current_other_username_color.get()
    message_canvas.tag_configure("other_header", justify="left", lmargin1=6, font=("TkDefaultFont", 12, "bold"), foreground=chosen_color, spacing1=10)
    save_style("other_username_color", chosen_color)
    dropdown_other_username_color.selection_clear()
    event.widget.master.focus()

def on_text_size_select(event):
    chosen_size = current_text_size.get()
    message_canvas.tag_configure("you_msg", justify="right", lmargin1=120, lmargin2=120, rmargin=6, font=(current_font.get(), int(chosen_size)), foreground=current_own_msg_color.get(), spacing1=2)
    message_canvas.tag_configure("other_msg", justify="left", lmargin1=6, lmargin2=6, rmargin=120, font=(current_font.get(), int(chosen_size)), foreground=current_other_msg_color.get(), spacing1=2)
    save_style("text_size", chosen_size)
    dropdown_text_size.selection_clear()
    event.widget.master.focus()

def on_theme_select(event):
    chosen_theme = current_theme.get()
    set_theme(chosen_theme, 0)
    dropdown_theme.selection_clear()
    event.widget.master.focus()

def load_styles():
    current_font.set(get_style("font"))
    current_own_msg_color.set(get_style("own_msg_color"))
    current_other_msg_color.set(get_style("other_msg_color"))
    current_own_username_color.set(get_style("own_username_color"))
    current_other_username_color.set(get_style("other_username_color"))
    current_text_size.set(get_style("text_size"))
    current_theme.set(get_style("theme")[0])
    if get_style("theme")[1] == 0:
        use_themes.set(True)
    else:
        use_themes.set(False)
    use_bg.set(str(get_style("bgp")) == "True")

def apply_styles():
    message_canvas.tag_configure("you_msg", justify="right", lmargin1=120, lmargin2=120, rmargin=6, font=(current_font.get(), current_text_size.get()), foreground=current_own_msg_color.get(), spacing1=2)
    message_canvas.tag_configure("other_msg", justify="left", lmargin1=6, lmargin2=6, rmargin=120, font=(current_font.get(), current_text_size.get()), foreground=current_other_msg_color.get(), spacing1=2)
    message_canvas.tag_configure("you_header", justify="right", rmargin=6, font=("TkDefaultFont", 12, "bold"), foreground=current_own_username_color.get(), spacing1=10)
    message_canvas.tag_configure("other_header", justify="left", lmargin1=6, font=("TkDefaultFont", 12, "bold"), foreground=current_other_username_color.get(), spacing1=10)

def clear_styles():
    current_font.set("")
    current_own_msg_color.set("")
    current_other_msg_color.set("")
    current_own_username_color.set("")
    current_other_username_color.set("")
    current_text_size.set("")
    use_bg.set(False)

def activate_themes():
    if use_themes.get() == True:
        dropdown_msg_color.grid_forget()
        dropdown_other_color.grid_forget()
        dropdown_username_color.grid_forget()
        dropdown_other_username_color.grid_forget()
        Own_message_label.grid_forget()
        Other_message_label.grid_forget()
        Own_username_label.grid_forget()
        Other_username_label.grid_forget()
        themes_label.grid(column=1, row=5, sticky=(N, W), padx=5)
        dropdown_themes.grid(column=1, row=6, sticky=(N, W), padx=5)
        set_theme(current_theme.get(),0)
    if use_themes.get() == False:
        dropdown_msg_color.grid(column=1, row=6, sticky=(N, W), padx=5)
        dropdown_other_color.grid(column=2, row=6, sticky=(N, W), padx=5)
        dropdown_username_color.grid(column=1, row=10, sticky=(N, W), padx=5)
        dropdown_other_username_color.grid(column=2, row=10, sticky=(N, W), padx=5)
        Own_message_label.grid(column=1, row=5, sticky=(N, W), padx=5)
        Other_message_label.grid(column=2, row=5, sticky=(N, W), padx=5)
        Own_username_label.grid(column=1, row=9, sticky=(N, W), padx=5)
        Other_username_label.grid(column=2, row=9, sticky=(N, W), padx=5)
        themes_label.grid_forget()
        dropdown_themes.grid_forget()
        set_theme(current_theme.get(),1)

def set_theme(theme_name, mode):
    if mode == 0:
        if theme_name == "Red":
            color1.set("snow")
            color2.set("LavenderBlush1")
            color3.set("red3")
            color4.set("crimson")
            color5.set("gray15")
            color6.set("dark red")
            color7.set("brown4")
            color8.set("LavenderBlush2")
            save_style("theme", ("Red",0))
        elif theme_name == "Blue":
            color1.set("white")
            color2.set("LightSteelBlue1")
            color3.set("RoyalBlue3")
            color4.set("cornflower blue")
            color5.set("gray15")
            color6.set("midnight blue")
            color7.set("LightSteelBlue4")
            color8.set("LightBlue2")
            save_style("theme", ("Blue",0))
        elif theme_name == "Green":
            color1.set("mint cream")
            color2.set("honeydew2")
            color3.set("SeaGreen4")
            color4.set("medium sea green")
            color5.set("gray15")
            color6.set("dark green")
            color7.set("DarkSeaGreen4")
            color8.set("honeydew3")
            save_style("theme", ("Green",0))
        elif theme_name == "Purple":
            color1.set("Ghost White")
            color2.set("lavender")
            color3.set("purple3")
            color4.set("orchid")
            color5.set("gray15")
            color6.set("indigo")
            color7.set("mediumpurple4")
            color8.set("thistle2")
            save_style("theme", ("Purple",0))
        elif theme_name == "Coastal":
            color1.set("#FCFBF8")
            color2.set("#D6E2E9")
            color3.set("#B5452D")
            color4.set("#2B6777")
            color5.set("#243036")
            color6.set("#144552")
            color7.set("#61737C")
            color8.set("#EAE2D6")
            save_style("theme", ("Coastal",0))
        message_canvas.configure(bg=color1.get())
        message_canvas.tag_configure("you_msg", justify="right", lmargin1=120, lmargin2=120, rmargin=6, font=(current_font.get(), current_text_size.get()),foreground=color6.get(), spacing1=2)
        message_canvas.tag_configure("other_msg", justify="left", lmargin1=6, lmargin2=6, rmargin=120, font=(current_font.get(), current_text_size.get()), foreground=color5.get(), spacing1=2)
        message_canvas.tag_configure("you_header", justify="right", rmargin=6, font=("TkDefaultFont", 12, "bold"), foreground=color3.get(), spacing1=10)
        message_canvas.tag_configure("other_header", justify="left", lmargin1=6, font=("TkDefaultFont", 12, "bold"), foreground=color6.get(), spacing1=10)
        message_canvas.tag_configure("you_time", justify="right", rmargin=6, font=("TkDefaultFont", 8), foreground=color7.get(), spacing1=2, spacing3=6)
        message_canvas.tag_configure("other_time", justify="left", lmargin1=6, font=("TkDefaultFont", 8), foreground=color7.get(), spacing1=2, spacing3=6)
        style.configure("Main.TFrame", background=color2.get())
        chats_canvas.configure(bg=color2.get())
        style.configure("Main.TLabel", background=color2.get(),foreground=color6.get())
        style.configure("Panel.TFrame", background=color8.get())
        style.configure("Panel.TLabel", background=color8.get()) 
        checkboxbg.configure(bg=color8.get())
        checkbox.configure( bg=color8.get())
        style.configure("save_Button.TButton", background=color8.get())
        contact_editor_canvas.configure(bg=color8.get())
        style.configure("Main.TButton", background=color2.get())
        style.configure("Chat_Button.TButton", font=("Helvetica", 14, "normal"), width=20, anchor="w", padding=3, foreground=color4.get(),background=color2.get())
    if mode == 1:
        default_bg = "SystemButtonFace"
        default_fg = "SystemButtonText"
        message_canvas.configure(bg="SystemWindow")
        apply_styles()
        message_canvas.tag_configure("you_time", justify="right", rmargin=6, font=("TkDefaultFont", 8), foreground="gray", spacing1=2, spacing3=6)
        message_canvas.tag_configure("other_time", justify="left", lmargin1=6, font=("TkDefaultFont", 8), foreground="gray", spacing1=2, spacing3=6)
        style.configure("Main.TFrame", background=default_bg)
        checkboxbg.configure(bg=default_bg, activebackground=default_bg)
        chats_canvas.configure(bg=default_bg)
        style.configure("Main.TLabel", background=default_bg, foreground=default_fg)
        style.configure("Panel.TFrame", background=default_bg)
        style.configure("Panel.TLabel", background=default_bg, foreground=default_fg)
        checkbox.configure(bg=default_bg, activebackground=default_bg)
        style.configure("save_Button.TButton", background=default_bg)
        contact_editor_canvas.configure(bg=default_bg)
        style.configure("Main.TButton", background=default_bg)
        style.configure("Chat_Button.TButton", font=("Helvetica", 14, "normal"), width=20, anchor="w", padding=3, foreground=default_fg, background=default_bg)
        save_style("theme", (theme_name,1))

def save_pw_if():
    if currentpw_entry.get() and newpw_entry.get() != "" :
        x = save_pw(currentpw_entry.get(), newpw_entry.get())
        if x == 0 :
            bad_pw.grid_forget()
            good_pw.grid(column=4, row=15, sticky=(N, W))
            currentpw_entry.delete(0,END)
            newpw_entry.delete(0,END)
        elif x == 1 :
            good_pw.grid_forget()
            bad_pw.grid(column=4, row=15, sticky=(N, W))

def activate_bg():
    if use_bg.get():
        bg_label.place(in_=message_canvas, x=0, y=0, relwidth=1, relheight=1)
        bg_label.lower(message_canvas)
        pywinstyles.set_opacity(message_canvas, value=0.75)
        save_style("bgp", "True")
    else:
        bg_label.place_forget()
        pywinstyles.set_opacity(message_canvas, value=1.0)
        save_style("bgp", "False")

try:
    import ctypes
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Chaff.ChatClient")
except Exception:
    pass

root = Tk()
root.title("Chaff")
try:
    _icon_base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    _icon_path = os.path.join(_icon_base_dir, "chaff_icon.ico")
    if os.path.exists(_icon_path):
        root.iconbitmap(default=_icon_path)
except Exception:
    pass
root.geometry("1100x550+20+20")
root.columnconfigure(0, weight=1)
root.rowconfigure(0, weight=1)

own_username = StringVar()
chat_username = StringVar()
own_userstring = StringVar()
open_chat_uid = StringVar()
chats_number = 0
page_number = 1
max_page = False
last_message = None
last_message_time = None
current_font = StringVar()
current_own_msg_color = StringVar()
current_other_msg_color = StringVar()
current_own_username_color = StringVar()
current_other_username_color = StringVar()
current_text_size = StringVar()
use_themes = BooleanVar()
current_theme = StringVar()
use_bg = BooleanVar()
#Theme
color1 = StringVar()
color2 = StringVar()
color3 = StringVar()
color4 = StringVar()
color5 = StringVar()
color6 = StringVar()
color7 = StringVar()
color8 = StringVar()

color_options = ["Black","Dim Gray","Slate Gray","Navy","Royal Blue",
                    "Blue","Dodger Blue","Steel Blue","Teal","Dark Green",
                    "Forest Green","Sea Green","Purple","Indigo","Dark Violet",
                    "Medium Violet Red","Crimson","Red","Dark Orange","Saddle Brown"
                        ]

# Fonts
fat_font = ("TkDefault", 24, "bold")
user_font = ("TkDefault", 14, "bold")
message_font = ("TkDefault", 12, "normal")
message_font2 = ("TkDefault", 14, "normal")
contact_font = ("TkDefault", 12, "bold")

style = ttk.Style()
style.configure("Chat_Button.TButton", font=("Helvetica", 14, "normal"), width=20, anchor="w", padding=3)
login_button_style = ttk.Style()
login_button_style.configure("Login_Button.TButton", font=("Helvetica", 11, "normal"), width=12, anchor="center", padding=3)
signup_button_style = ttk.Style()
signup_button_style.configure("Signup_Button.TButton", font=("Helvetica", 11, "normal"), anchor="center", padding=3)
style3 = ttk.Style()
style3.configure("save_Button.TButton", font=("Helvetica", 12, "normal"), width=15, anchor="center", padding=3)
checkbox = ttk.Style()
checkbox.configure("Settings.TCheckbutton", font=contact_font)
style.layout("Panel.TFrame", [("Colored.border", {"sticky": "nswe"})])

if "Colored.border" not in style.element_names():
    style.element_create("Colored.border", "from", "default")
style.layout("Main.TFrame", [("Colored.border", {"sticky": "nswe"})])

mainframe = ttk.Frame(root, padding=12)
mainframe.columnconfigure(1, weight=1)
mainframe.rowconfigure(2, weight=1)
mainframe.configure(style="Main.TFrame")

login_frame = ttk.Frame(root, padding=12)
login_frame.grid(column=0, row=0, sticky=(N, W, E, S))
login_frame.columnconfigure(0, weight=1)
login_frame.rowconfigure(0, weight=1)

login_window = ttk.Frame(login_frame, width=500, borderwidth=1, relief="solid", padding= 4)
login_window.grid(column=0, row=0)

ttk.Label(login_window, text="Log In", font=fat_font, padding=5).grid(column=0, row=0, columnspan=2)
ttk.Label(login_window, text="UID", font=user_font, padding=5).grid(column=0, row=1, columnspan=2)
login_entry = ttk.Entry(login_window, width=20, font=message_font)
login_entry.grid(column=0, row=2, columnspan=2)
ttk.Label(login_window, text="Password", font=user_font, padding=5).grid(column=0, row=3, columnspan=2)
password_entry = ttk.Entry(login_window, width=20, font=message_font, show="*")
password_entry.grid(column=0, row=4, columnspan=2)
ttk.Button(login_window, text="Sign Up", style="Login_Button.TButton", command=tosignup).grid(column=0, row=5, pady=7)
login_button = ttk.Button(login_window, text="Log In", style="Login_Button.TButton", command=lambda: check_login_if(login_entry.get(), password_entry.get()))
login_button.grid(column=1, row=5, pady=7)
bad_login = ttk.Label(login_window, text="Wrong UID or Password", font=("TkDefault", 10, "bold"), foreground="red")

signup_window = ttk.Frame(login_frame, width=500, borderwidth=1, relief="solid", padding= 4)

ttk.Label(signup_window, text="Sign Up", font=fat_font, padding=5).grid(column=0, row=0, columnspan=2)
ttk.Label(signup_window, text="Password", font=user_font, padding=5).grid(column=0, row=3, columnspan=2)
ttk.Label(signup_window, text="Invite Code", font=user_font, padding=5).grid(column=0, row=1, columnspan=2)
invite_entry = ttk.Entry(signup_window, width=20, font=message_font)
invite_entry.grid(column=0, row=2, columnspan=2)
npassword_entry = ttk.Entry(signup_window, width=20, font=message_font, show="*")
npassword_entry.grid(column=0, row=4, columnspan=2)
signup_button = ttk.Button(signup_window, text="Sign Up", style="Login_Button.TButton", command= lambda: sign_up_if(npassword_entry.get(),invite_entry.get()))
signup_button.grid(column=0, row=7, pady=7)
tologin_button = ttk.Button(signup_window, text="Log In", style="Login_Button.TButton", command=tologin)
tologin_button.grid(column=1, row=7, pady=7)
bad_invite = ttk.Label(signup_window, text="Invalid invite code", font=("TkDefault", 10, "bold"), foreground="red",anchor=CENTER)
no_cridentials = ttk.Label(signup_window, text="Enter invite code and password", font=("TkDefault", 8, "bold"), foreground="red",anchor=CENTER)
success_window = ttk.Frame(login_frame, width=500, borderwidth=1, relief="solid", padding= 4)
ttk.Label(success_window, text="Sign Up Successfull", font=("TkDefault", 22, "bold"), foreground="Green",anchor=CENTER).grid(row=0,column=0)
ttk.Label(success_window, text="This is your UID, it is used to log in.", font=("TkDefault", 13, "bold"),anchor=CENTER).grid(row=1,column=0)
ttk.Label(success_window, text="Please save it.", font=("TkDefault", 13, "bold"),anchor=CENTER).grid(row=2,column=0)
text_box = ttk.Entry(success_window, font=("TkDefault", 12, "normal"), justify="center")
ttk.Button(success_window, text="Continue to Log In", style="Signup_Button.TButton", command=finish_signup).grid(row=4,column=0, pady=7)

#Changable Button
Option_button = ttk.Button(mainframe, text="Options", command=open_menu, style="Main.TButton")
Option_button.grid(column=2, row=1, sticky=(E))

Chats_button = ttk.Button(mainframe, text="Chats", command=open_chats, style="Main.TButton")

#First Column
Options_box = ttk.Frame(mainframe, width=500, borderwidth=1, relief="solid", padding= 4, style="Panel.TFrame")
Options_box.columnconfigure(1, weight=1)
Options_box.rowconfigure(1, weight=1)

chat_box = ttk.Frame(mainframe, width=500, borderwidth=1, relief="solid")
chat_box.columnconfigure(1, weight=1)
chat_box.rowconfigure(2, weight=1)

omb = ttk.Button(chat_box, text="Older Messages", command=previous_page)
nmb = ttk.Button(chat_box, text="Newer Messages", command=next_page)

message_canvas = Text(chat_box, wrap="word", state="disabled", borderwidth=1, relief="solid", font=message_font, spacing1=2, spacing3=6)
message_canvas.grid(column=1, row=2, columnspan=4, sticky=NSEW)
message_canvas.rowconfigure(2,weight=1)

chat_scrollbar = ttk.Scrollbar(chat_box, orient="vertical", command=message_canvas.yview)
chat_scrollbar.grid(column=5, row=2, sticky=(N, S, W))
message_canvas.configure(yscrollcommand=chat_scrollbar.set)

base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
bg_path = os.path.join(base_dir, "chat_bg.png")
bg_photo = PhotoImage(file=bg_path)
bg_label = Label(chat_box, image=bg_photo, bd=0)
bg_label.place(in_=message_canvas, x=0, y=0, relwidth=1, relheight=1)
bg_label.lower(message_canvas)
root.update_idletasks()
pywinstyles.set_opacity(message_canvas, value=0.75)

#Tags
message_canvas.tag_configure("you_time", justify="right", rmargin=6, font=("TkDefaultFont", 8), foreground="gray", spacing1=2, spacing3=6)
message_canvas.tag_configure("other_time", justify="left", lmargin1=6, font=("TkDefaultFont", 8), foreground="gray", spacing1=2, spacing3=6)

#Settings
Settings_box = ttk.Frame(Options_box, width=500, style="Panel.TFrame")

ttk.Label(Settings_box, text="Settings", font=("TkDefault", 16, "bold"), padding=(5,5,5,5), style="Panel.TLabel").grid(column=1, row=1, sticky=(N, W))

ttk.Label(Settings_box, text="Message Font", font=contact_font, padding=(5,5,5,5), style="Panel.TLabel").grid(column=1, row=2, sticky=(N, W))
dropdown_msg_font = ttk.Combobox(Settings_box, textvariable=current_font, 
    values=["TkDefaultFont", "Segoe UI", "Calibri", "Times New Roman",
    "Georgia", "Cascadia Mono", "Consolas", "Comic Sans MS", "Segoe Print"],
    state="readonly", font=message_font, width=20
        )
dropdown_msg_font.grid(column=1, row=3, sticky=NW, padx=5, pady=5)

checkbox = Checkbutton(Settings_box,text="Use Themes",font=contact_font,variable=use_themes,command=activate_themes,selectcolor="white",highlightthickness=0)
checkbox.grid(column=1, row=4, sticky=(N, W), padx=5, pady=10)

themes_label = ttk.Label(Settings_box, text="Theme", font=contact_font, padding=(5,5,5,5), style="Panel.TLabel")
dropdown_themes = ttk.Combobox(Settings_box, textvariable=current_theme, values=["Red", "Purple", "Blue", "Green", "Coastal"], state="readonly", font=message_font, width=20)

Own_message_label = ttk.Label(Settings_box, text="Own Message Color", font=contact_font, padding=(5,5,5,5), style="Panel.TLabel")
Own_message_label.grid(column=1, row=5, sticky=(N, W))
dropdown_msg_color = ttk.Combobox(Settings_box, textvariable=current_own_msg_color, values=color_options, state="readonly", font=message_font, width=20)
dropdown_msg_color.grid(column=1, row=6, sticky=(N, W), padx=5)

Other_message_label = ttk.Label(Settings_box, text="Other Message Color", font=contact_font, padding=(5,5,5,5), style="Panel.TLabel")
Other_message_label.grid(column=2, row=5, sticky=(N, W))
dropdown_other_color = ttk.Combobox(Settings_box, textvariable=current_other_msg_color, values=color_options, state="readonly", font=message_font, width=20)
dropdown_other_color.grid(column=2, row=6, sticky=(N, W), padx=5)

Own_username_label = ttk.Label(Settings_box, text="Own Username Color", font=contact_font, padding=(5,25,5,5), style="Panel.TLabel")
Own_username_label.grid(column=1, row=9, sticky=(N, W))
dropdown_username_color = ttk.Combobox(Settings_box, textvariable=current_own_username_color, values=color_options, state="readonly", font=message_font, width=20)
dropdown_username_color.grid(column=1, row=10, sticky=(N, W), padx=5)

Other_username_label = ttk.Label(Settings_box, text="Other Username Color", font=contact_font, padding=(5,25,5,5), style="Panel.TLabel")
Other_username_label.grid(column=2, row=9, sticky=(N, W))
dropdown_other_username_color = ttk.Combobox(Settings_box, textvariable=current_other_username_color, values=color_options, state="readonly", font=message_font, width=20)
dropdown_other_username_color.grid(column=2, row=10, sticky=(N, W), padx=5)

ttk.Label(Settings_box, text="Text Size", font=contact_font, padding=(5,25,5,5), style="Panel.TLabel").grid(column=1, row=11, sticky=(N, W))
dropdown_text_size = ttk.Combobox(Settings_box, textvariable=current_text_size, values=[i for i in range(1, 31)], state="readonly", font=message_font, width=20)
dropdown_text_size.grid(column=1, row=12, sticky=(N, W), padx=5)

ttk.Label(Settings_box, text="Change Password", font=contact_font, padding=(5,25,5,5), style="Panel.TLabel").grid(column=1, row=13, sticky=(N, W))
ttk.Label(Settings_box, text="Enter Old Password", font=message_font, padding=(5,2,5,5), style="Panel.TLabel").grid(column=1, row=14, sticky=(N, W))
ttk.Label(Settings_box, text="Choose New Password", font=message_font, padding=(5,2,5,5), style="Panel.TLabel").grid(column=2, row=14, sticky=(N, W))
currentpw_entry = ttk.Entry(Settings_box, width=20, font=message_font, show="*")
newpw_entry = ttk.Entry(Settings_box, width=20, font=message_font)
currentpw_entry.grid(column=1, row=15, sticky=(N, W), padx=5, pady=4)
newpw_entry.grid(column=2, row=15, sticky=(N, W), padx=5, pady=4)
ttk.Button(Settings_box, text="Confirm Change",command=save_pw_if, style="save_Button.TButton").grid(column=3, row=15, sticky=(N, E), padx=5)
good_pw = ttk.Label(Settings_box, text="Change Successful", font=message_font, padding=(5,5,5,5), style="Panel.TLabel", foreground="green")
bad_pw = ttk.Label(Settings_box, text="Incorrect Password", font=message_font, padding=(5,5,5,5), style="Panel.TLabel", foreground="red")

checkboxbg = Checkbutton(Settings_box,text="Use Background",font=contact_font,variable=use_bg,command=activate_bg,selectcolor="white",highlightthickness=0)
checkboxbg.grid(column=1, row=16, sticky=(N, W), padx=5, pady=10)

#Add Contact
newcontact_box = ttk.Frame(Options_box, width=500, padding=10, borderwidth=1, relief="solid")

ttk.Label(newcontact_box, text="Add Contact", font=("TkDefault", 16, "bold"), padding=5).grid(column=1, row=1, columnspan=2)
ttk.Label(newcontact_box, text="UID", font=user_font, padding=5).grid(column=1, row=2, columnspan=2)
uid_entry = ttk.Entry(newcontact_box, width=20, font=message_font)
uid_entry.grid(column=1, row=3, columnspan=2)
ttk.Label(newcontact_box, text="Name", font=user_font, padding=5).grid(column=1, row=4, columnspan=2)
name_entry = ttk.Entry(newcontact_box, width=20, font=message_font)
name_entry.grid(column=1, row=5, sticky=(W))
save_button = ttk.Button(newcontact_box, text="Save", style="Login_Button.TButton", command=lambda: add_contact_if(uid_entry.get(), name_entry.get()))
save_button.grid(column=1, row=7, pady=7)
already_exists = ttk.Label(newcontact_box, text="This Contact already exists", font=("TkDefault", 10, "bold"), foreground="red")
not_filled = ttk.Label(newcontact_box, text="Please enter UID and Name", font=("TkDefault", 10, "bold"), foreground="red")
no_exist = ttk.Label(newcontact_box, text="This UID doesn't exist", font=("TkDefault", 10, "bold"), foreground="red")

#Credits
Credits_box = ttk.Frame(Options_box, width=500, style="Panel.TFrame")
Credits_box.columnconfigure(1, weight=1)

ttk.Label(Credits_box, text="Credits", font=fat_font, padding=5, anchor="center", style="Panel.TLabel").grid(column=1, row=0, sticky=(W, E))
ttk.Label(Credits_box, text="Programming :", font=user_font, padding=5, anchor="center", style="Panel.TLabel").grid(column=1, row=2, sticky=(W, E))
ttk.Label(Credits_box, text="Tim Frauenfelder, Bernard Rognon", font=message_font, padding=2, anchor="center", style="Panel.TLabel").grid(column=1, row=3, sticky=(W, E))
ttk.Label(Credits_box, text="Supervised by :", font=user_font, padding=5, anchor="center", style="Panel.TLabel").grid(column=1, row=4, sticky=(W, E))
ttk.Label(Credits_box, text="Thomas Graf", font=message_font, padding=2, anchor="center", style="Panel.TLabel").grid(column=1, row=5, sticky=(W, E))
ttk.Label(Credits_box, text="Background Picture Artist :", font=user_font, padding=5, anchor="center", style="Panel.TLabel").grid(column=1, row=6, sticky=(W, E))
ttk.Label(Credits_box, text="Irina Läubli", font=message_font, padding=2, anchor="center", style="Panel.TLabel").grid(column=1, row=7, sticky=(W, E))
ttk.Label(Credits_box, text="Special Thanks to :", font=user_font, padding=5, anchor="center", style="Panel.TLabel").grid(column=1, row=8, sticky=(W, E))
ttk.Label(Credits_box, text="Felix Angerer, Silas Roth", font=message_font, padding=2, anchor="center", style="Panel.TLabel").grid(column=1, row=9, sticky=(W, E))

#contact editor
contact_editor_box = ttk.Frame(Options_box, style="Panel.TFrame")
contact_editor_box.columnconfigure(1, weight=1)
contact_editor_box.rowconfigure(1, weight=1)

contact_editor_canvas = Canvas(contact_editor_box, highlightthickness=0)
contact_editor_canvas.grid(column=1, row=1, sticky=NSEW)

contact_editor_frame = ttk.Frame(contact_editor_canvas, style="Panel.TFrame")
contact_editor_frame.columnconfigure(6, weight=1)

contact_window = contact_editor_canvas.create_window((0, 0), window=contact_editor_frame, anchor="nw")

contact_editor_frame.bind( "<Configure>", lambda e: contact_editor_canvas.configure(scrollregion=contact_editor_canvas.bbox("all")))
contact_editor_canvas.bind( "<Configure>", lambda e: contact_editor_canvas.itemconfig(contact_window, width=e.width))

contact_scrollbar = ttk.Scrollbar(contact_editor_box, orient="vertical", command=contact_editor_canvas.yview)
contact_scrollbar.grid(column=2, row=1, sticky=NS)
contact_editor_canvas.configure(yscrollcommand=contact_scrollbar.set)

#confirm logout
confirm_logout_box = ttk.Frame(Options_box, width=500, style="Panel.TFrame")
ttk.Label(confirm_logout_box, text="Are you sure you want to log out?", font=("TkDefault", 16, "bold"), foreground="red", padding=(5,5,5,5), style="Panel.TLabel").grid(column=1, row=1, columnspan=2)
ttk.Button(confirm_logout_box, text="Yes", style="save_Button.TButton", command=logout_if).grid(column=1, row=2)
ttk.Button(confirm_logout_box, text="No", style="save_Button.TButton", command=close_logout).grid(column=2, row=2)

# Send message 
chat_entry = ttk.Entry(chat_box, width=40, font=message_font)
send_button = ttk.Button(chat_box,text="Send",command= lambda : send_message_if(chat_entry.get(),open_chat_uid.get()))

#Second Column
Column_two = ttk.Frame(mainframe, width=200, padding= 0,style="Main.TFrame")
Column_two.grid(column=2, row=2, sticky=(N, W, E, S))
Column_two.columnconfigure(1, weight=1)
Column_two.rowconfigure(1, weight=1)

chats_canvas = Canvas(Column_two, width=248, highlightthickness=0)
chats_canvas.grid(column=1,row=1, sticky=NSEW)

chat_list = ttk.Frame(chats_canvas, width=200, padding= (7,0,7,0),style="Main.TFrame")
chats_canvas.create_window((0, 0), window=chat_list, anchor="nw")
chat_list.columnconfigure(1, weight=1)

chat_list.bind("<Configure>",lambda e: chats_canvas.configure(scrollregion=chats_canvas.bbox("all")))

scrollbar = ttk.Scrollbar(mainframe, orient="vertical", command=chats_canvas.yview)
scrollbar.grid(row=2,column=3, sticky=NS)

chats_canvas.configure(yscrollcommand=scrollbar.set)

ttk.Label(chat_list, text="Chats", font=("TkDefault", 16, "bold"), padding=(5,0,5,5), style="Main.TLabel").grid(column=1, row=1, sticky=(N, W, E, S))

menu_list = ttk.Frame(Column_two, width=200, padding= (7,0,7,0),style="Main.TFrame")
menu_list.columnconfigure(1, weight=1)

# Options
ttk.Label(menu_list, text="Options", font=("TkDefault", 16, "bold"), padding=(5,0,5,5), style="Main.TLabel").grid(column=1, row=1, sticky=(N, W, E, S))

ttk.Button(menu_list, text="Settings", style="Chat_Button.TButton", command=open_settings).grid(column=1, row=2, sticky=(W))
ttk.Button(menu_list, text="Add Contact", style="Chat_Button.TButton", command=open_add_contact).grid(column=1, row=3, sticky=(W))
ttk.Button(menu_list, text="Credits", style="Chat_Button.TButton", command=open_credits).grid(column=1, row=4, sticky=(W))
ttk.Button(menu_list, text="Contacts", style="Chat_Button.TButton", command=open_contacts).grid(column=1, row=5, sticky=(W))
ttk.Button(menu_list, text="Logout", style="Chat_Button.TButton", command=open_confirm_logout).grid(column=1, row=6, sticky=(W))

login_entry.focus()
root.bind('<Return>', lambda event: login_button.invoke())
root.bind_all("<MouseWheel>", on_mousewheel)
dropdown_msg_font.bind("<<ComboboxSelected>>", on_msg_font_select)
dropdown_msg_color.bind("<<ComboboxSelected>>", on_own_msg_color_select)
dropdown_other_color.bind("<<ComboboxSelected>>", on_other_msg_color_select)
dropdown_username_color.bind("<<ComboboxSelected>>", on_own_username_color_select)
dropdown_other_username_color.bind("<<ComboboxSelected>>", on_other_username_color_select)
dropdown_text_size.bind("<<ComboboxSelected>>", on_text_size_select)
dropdown_themes.bind("<<ComboboxSelected>>", on_theme_select)

def refresh_chat_list(): # Rebuilds the chat sidebar buttons from the current contacts list.
    for child in chat_list.winfo_children():
        if isinstance(child, ttk.Button):
            child.destroy()
    build_chats()

register_ui_callbacks(
    get_active_uid=lambda: open_chat_uid.get(),
    on_message=lambda msg: root.after(0, lambda m=msg: load_new_message_if(m)),
    on_new_chat=lambda: root.after(0, refresh_chat_list)
)

logindata = is_loggedin()
if logindata[0] == 1 :
    number, uid, password = logindata
    check_login_if(uid, password)

root.mainloop()