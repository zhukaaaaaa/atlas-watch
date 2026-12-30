# Preserve Unicode when looking up city aliases

**Simulation only.** Draft for human review. No production code changed.

The adapter removed Cyrillic characters before lookup. Almaty still resolved but Алматы returned no records.
The model selected check_english. A fixed repair template removed the ASCII conversion.
The test uses a two-entry alias map. Other cities are stubbed, so this does not establish a fix for Atlas.

| Input | Before | After |
|---|---|---|
| Almaty | ok | ok |
| Алматы | empty | ok |

~~~diff
--- a/demo_adapter.py
+++ b/demo_adapter.py
@@ -1,4 +1,4 @@
 def lookup(query):
     aliases = {"almaty": "1526384", "алматы": "1526384"}
-    key = query.encode("ascii", "ignore").decode().casefold()
+    key = query.casefold()
     return aliases.get(key)
~~~

Reproduce with python repair_demo.py. Check mixed scripts and Unicode normalization before extending this rule.
