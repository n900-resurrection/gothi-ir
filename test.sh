TEST_NAME=gothi-ir
need_pkg gothi-ir
ok manifest test -f /opt/gothi/modules/ir/module.json
ok sample-installed test -f /opt/gothi/ir/Samsung_TV_basic.ir
contains module-found "Infrared (python)" sh -c 'PYTHONPATH=/opt/gothi/lib python3 -W ignore -m gothi --modules'
contains no-failures "0 failed" sh -c 'PYTHONPATH=/opt/gothi/lib python3 -W ignore -m gothi --modules'

# the sample is parsed and every button is encoded (the code of the module on the phone, the Python of the phone)
encodes() {
    PYTHONPATH=/opt/gothi/lib:/opt/gothi/modules/ir python3 -W ignore -c '
import ir_lib
b, e = ir_lib.parse(open("/opt/gothi/ir/Samsung_TV_basic.ir").read())
n = [len(ir_lib.encode(x).timings) for x in b]
print("buttons", len(b), "errors", len(e), "lengths", sorted(set(n)))'
}
contains sample-encodes "buttons 34 errors 0 lengths [67]" encodes

# the real driver, WITHOUT sending: load it (sudo, as the user), open the device, read the features, set the carrier and the duty cycle, unload it
driver_probe() {
    su user -c 'PYTHONPATH=/opt/gothi/lib:/opt/gothi/modules/ir python3 -W ignore -c "
import fcntl, struct, ir_lirc
t = ir_lirc.Transmitter()
t.open()
buf = bytearray(4); fcntl.ioctl(t.fd, ir_lirc.LIRC_GET_FEATURES, buf)
print(\"features 0x%08x\" % struct.unpack(\"I\", bytes(buf))[0])
fcntl.ioctl(t.fd, ir_lirc.LIRC_SET_SEND_CARRIER, struct.pack(\"I\", 38000))
fcntl.ioctl(t.fd, ir_lirc.LIRC_SET_SEND_DUTY_CYCLE, struct.pack(\"I\", 33))
t.close()
print(\"closed\")"'
}
# when /dev/lirc0 exists, somebody (a running gothi with this module) has the driver: do not touch it
if [ -e /dev/lirc0 ]; then
    skip driver-features "the IR driver is in use now (gothi is open on the module)"
    skip driver-unloaded "the IR driver is in use now"
    skip driver-is-unloaded-again "the IR driver is in use now"
else
    contains driver-features "features 0x00000302" driver_probe
    contains driver-unloaded "closed" driver_probe
    no_device_left() { [ ! -e /dev/lirc0 ] && echo unloaded; }
    contains driver-is-unloaded-again "unloaded" no_device_left
fi
summary
