# Config Rollback Results

- Device: **branch-rtr-03**
- Snapshot: **pre-change**
- Applied: **False**
- Verified: **False**
- Added: **4**
- Removed: **4**

```diff
--- running
+++ snapshot
@@ -1,9 +1,9 @@
 hostname branch-rtr-03
 interface GigabitEthernet0/1
- description Temporary guest LAN
- ip address 10.50.0.1 255.255.255.0
- ip helper-address 10.99.0.20
+ description User LAN
+ ip address 10.40.0.1 255.255.255.0
+ ip helper-address 10.99.0.10
  no shutdown
 router ospf 30
- network 10.50.0.0 0.0.0.255 area 0
+ network 10.40.0.0 0.0.0.255 area 0
 end
```
