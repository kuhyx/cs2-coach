#include "my_application.h"

#include <flutter_linux/flutter_linux.h>

#include <algorithm>
#include <cstring>

#include "flutter/generated_plugin_registrant.h"
#include "no_wait.h"

struct _MyApplication {
  GtkApplication parent_instance;
  char** dart_entrypoint_arguments;
};

G_DEFINE_TYPE(MyApplication, my_application, GTK_TYPE_APPLICATION)

// The sizes of the windows that are not the lock, before the zoom. The strip is
// as wide as its monitor.
static const int kStripHeight = 60;
static const int kChatWidth = 640;
static const int kChatHeight = 480;
static const int kPopupWidth = 660;
static const int kPopupHeight = 240;

// Makes [window] the strip, the chat or the popup, on the first monitor. Same
// zoom as zoomOf() of gatelock_window.
static void place(GtkWindow* window, const char* kind) {
  GdkDisplay* display = gdk_display_get_default();
  GdkMonitor* monitor = gdk_display_get_primary_monitor(display);
  if (monitor == nullptr) monitor = gdk_display_get_monitor(display, 0);
  GdkRectangle area = {0, 0, 1366, 768};
  if (monitor != nullptr) gdk_monitor_get_geometry(monitor, &area);
  const double zoom =
      std::max(1.0, std::min(area.width / 1920.0, area.height / 1080.0));
  if (strcmp(kind, "strip") == 0) {
    gtk_window_set_type_hint(window, GDK_WINDOW_TYPE_HINT_DOCK);
    gtk_window_set_accept_focus(window, FALSE);
    gtk_window_set_decorated(window, FALSE);
    gtk_window_set_default_size(window, area.width,
                                static_cast<int>(kStripHeight * zoom));
    gtk_window_move(window, area.x, area.y);
    return;
  }
  const bool is_chat = strcmp(kind, "chat") == 0;
  gtk_window_set_type_hint(window, GDK_WINDOW_TYPE_HINT_DIALOG);
  gtk_window_set_position(window, GTK_WIN_POS_CENTER);
  gtk_window_set_default_size(
      window,
      static_cast<int>((is_chat ? kChatWidth : kPopupWidth) * zoom),
      static_cast<int>((is_chat ? kChatHeight : kPopupHeight) * zoom));
}

// Shows a plain window with its first frame, so it never flashes black.
static void first_frame_cb(GtkWidget* window, FlView* view) {
  gtk_widget_show(window);
}

// Implements GApplication::activate.
static void my_application_activate(GApplication* application) {
  MyApplication* self = MY_APPLICATION(application);

  const char* kind = self->dart_entrypoint_arguments[0];
  const bool is_lock = kind == nullptr || strcmp(kind, "lock") == 0;
  // A popup is not managed by the window manager: no key or rule of i3 can
  // move, cover or close it.
  GtkWindow* window = GTK_WINDOW(g_object_new(
      GTK_TYPE_APPLICATION_WINDOW, "application", application, "type",
      is_lock ? GTK_WINDOW_POPUP : GTK_WINDOW_TOPLEVEL, nullptr));
  if (is_lock) {
    gtk_window_set_title(window, "gatelock");
  } else {
    gtk_window_set_title(window, strcmp(kind, "chat") == 0 ? "Claude" : "Today");
    place(window, kind);
  }
  no_wait_finish(window);

  g_autoptr(FlDartProject) project = fl_dart_project_new();
  fl_dart_project_set_dart_entrypoint_arguments(
      project, self->dart_entrypoint_arguments);

  FlView* view = fl_view_new(project);
  GdkRGBA background_color;
  // Background defaults to black, override it here if necessary, e.g. #00000000
  // for transparent.
  gdk_rgba_parse(&background_color, "#000000");
  fl_view_set_background_color(view, &background_color);
  gtk_widget_show(GTK_WIDGET(view));
  gtk_container_add(GTK_CONTAINER(window), GTK_WIDGET(view));

  // The lock is not shown here: Dart shows it once it knows where the monitors
  // are.
  if (!is_lock) {
    g_signal_connect_swapped(view, "first-frame", G_CALLBACK(first_frame_cb),
                             window);
  }
  gtk_widget_realize(GTK_WIDGET(view));

  fl_register_plugins(FL_PLUGIN_REGISTRY(view));

  gtk_widget_grab_focus(GTK_WIDGET(view));
}

// Implements GApplication::local_command_line.
static gboolean my_application_local_command_line(GApplication* application,
                                                  gchar*** arguments,
                                                  int* exit_status) {
  MyApplication* self = MY_APPLICATION(application);
  // Strip out the first argument as it is the binary name.
  self->dart_entrypoint_arguments = g_strdupv(*arguments + 1);

  g_autoptr(GError) error = nullptr;
  if (!g_application_register(application, nullptr, &error)) {
    g_warning("Failed to register: %s", error->message);
    *exit_status = 1;
    return TRUE;
  }

  g_application_activate(application);
  *exit_status = 0;

  return TRUE;
}

// Implements GApplication::startup.
static void my_application_startup(GApplication* application) {
  // MyApplication* self = MY_APPLICATION(object);

  // Perform any actions required at application startup.

  G_APPLICATION_CLASS(my_application_parent_class)->startup(application);
}

// Implements GApplication::shutdown.
static void my_application_shutdown(GApplication* application) {
  // MyApplication* self = MY_APPLICATION(object);

  // Perform any actions required at application shutdown.

  G_APPLICATION_CLASS(my_application_parent_class)->shutdown(application);
}

// Implements GObject::dispose.
static void my_application_dispose(GObject* object) {
  MyApplication* self = MY_APPLICATION(object);
  g_clear_pointer(&self->dart_entrypoint_arguments, g_strfreev);
  G_OBJECT_CLASS(my_application_parent_class)->dispose(object);
}

static void my_application_class_init(MyApplicationClass* klass) {
  G_APPLICATION_CLASS(klass)->activate = my_application_activate;
  G_APPLICATION_CLASS(klass)->local_command_line =
      my_application_local_command_line;
  G_APPLICATION_CLASS(klass)->startup = my_application_startup;
  G_APPLICATION_CLASS(klass)->shutdown = my_application_shutdown;
  G_OBJECT_CLASS(klass)->dispose = my_application_dispose;
}

static void my_application_init(MyApplication* self) {}

MyApplication* my_application_new() {
  // Set the program name to the application ID, which helps various systems
  // like GTK and desktop environments map this running application to its
  // corresponding .desktop file. This ensures better integration by allowing
  // the application to be recognized beyond its binary name.
  g_set_prgname(APPLICATION_ID);

  return MY_APPLICATION(g_object_new(my_application_get_type(),
                                     "application-id", APPLICATION_ID, "flags",
                                     G_APPLICATION_NON_UNIQUE, nullptr));
}
