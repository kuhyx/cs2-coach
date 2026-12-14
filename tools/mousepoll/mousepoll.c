// SPDX-License-Identifier: GPL-2.0
/*
 * mousepoll: poll one USB mouse faster than its descriptor asks.
 *
 * usbhid's mousepoll= sets only the URB interval, which xHCI ignores: xHCI takes
 * the interval from the endpoint descriptor when the endpoint is added. This
 * module lowers bInterval of the device's interrupt IN endpoints in memory and
 * resets the configuration, so xHCI adds the endpoints again with the new
 * interval. Rebind usbhid afterwards (mousepoll.sh does) so its URB restarts.
 * The descriptor is re-read on replug or reboot: load the module again then.
 */
#include <linux/module.h>
#include <linux/usb.h>

static ushort vid = 0x046d, pid = 0xc077, interval = 1;
module_param(vid, ushort, 0444);
module_param(pid, ushort, 0444);
module_param(interval, ushort, 0444);
MODULE_PARM_DESC(interval, "bInterval in ms for low/full-speed devices (1 = 1000 Hz)");

static struct usb_device *found;

static int match(struct usb_device *udev, void *data)
{
	if (le16_to_cpu(udev->descriptor.idVendor) == vid &&
	    le16_to_cpu(udev->descriptor.idProduct) == pid && !found) {
		found = usb_get_dev(udev);
		return 1;
	}
	return 0;
}

static int __init mousepoll_init(void)
{
	struct usb_host_config *cfg;
	int i, j, patched = 0, ret;

	if (!interval || interval > 255)
		return -EINVAL;
	usb_for_each_dev(NULL, match);
	if (!found) {
		pr_info("mousepoll: no %04x:%04x\n", vid, pid);
		return -ENODEV;
	}
	usb_lock_device(found);
	cfg = found->actconfig;
	for (i = 0; cfg && i < cfg->desc.bNumInterfaces; i++) {
		struct usb_host_interface *alt = cfg->interface[i]->cur_altsetting;

		for (j = 0; j < alt->desc.bNumEndpoints; j++) {
			struct usb_endpoint_descriptor *d = &alt->endpoint[j].desc;

			if (usb_endpoint_is_int_in(d) && d->bInterval > interval) {
				pr_info("mousepoll: %s ep %02x bInterval %u -> %u\n",
					dev_name(&found->dev), d->bEndpointAddress, d->bInterval, interval);
				d->bInterval = interval;
				patched++;
			}
		}
	}
	ret = patched ? usb_reset_configuration(found) : 0;
	usb_unlock_device(found);
	usb_put_dev(found);
	found = NULL;
	if (ret)
		pr_warn("mousepoll: reset configuration failed: %d\n", ret);
	/* Nothing to keep loaded: the change lives in the device's descriptors. */
	return ret ? ret : -EAGAIN;
}

module_init(mousepoll_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Faster polling for one USB mouse on xHCI");
