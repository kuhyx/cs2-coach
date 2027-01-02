#include <glib.h>

#include <cstring>

#include "my_application.h"
#include "no_wait.h"

int main(int argc, char** argv) {
  // Only the lock covers monitors that may sleep; the others are plain windows.
  if (argc > 1 && strcmp(argv[1], "lock") == 0) no_wait_begin(argv);
  g_autoptr(MyApplication) app = my_application_new();
  return g_application_run(G_APPLICATION(app), argc, argv);
}
