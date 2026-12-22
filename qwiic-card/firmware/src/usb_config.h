// Based on ch32fun's usbfs_cdc_tty example, MIT, Copyright (c) 2023-2024 CNLohr and contributors.
#pragma once

#include "funconfig.h"
#include "ch32fun.h"

#define FUSB_BUFFERS_NUMBER 4
#define FUSB_EP1_MODE USBFS_EP_MODE_TX
#define FUSB_EP2_MODE USBFS_EP_MODE_RX
#define FUSB_EP3_MODE USBFS_EP_MODE_TX
#define FUSB_SUPPORTS_SLEEP 0
#define FUSB_HID_INTERFACES 0
#define FUSB_CURSED_TURBO_DMA 0
#define FUSB_HID_USER_REPORTS 0
#define FUSB_IO_PROFILE 0
#define FUSB_USE_HPE 0
#define FUSB_USER_HANDLERS 1
#define FUSB_USE_DMA7_COPY 0
#define FUSB_VDD_5V FUNCONF_USE_5V_VDD

#include "usb_defines.h"

static const uint8_t device_descriptor[] = {
	18, 1,
	0x10, 0x01, // USB 1.1
	2, 0, 0, // CDC
	64,
	0x09, 0x12, // VID, shared by ch32fun's examples
	0x35, 0xd0, // PID
	0x01, 0x00,
	1, 2, 3,
	1,
};

static const uint8_t config_descriptor[] = {
	9, 2, 67, 0, 2, 1, 0, 0x80, 100, // 200 mA

	9, 4, 0, 0, 1, 2, 2, 1, 0, // CDC control interface
	5, 0x24, 0, 0x10, 0x01,
	5, 0x24, 1, 0, 1,
	4, 0x24, 2, 2,
	5, 0x24, 6, 0, 1,
	7, 5, 0x81, 3, 64, 0, 1,

	9, 4, 1, 0, 2, 0x0a, 0, 0, 0, // CDC data interface
	7, 5, 0x02, 2, 64, 0, 0,
	7, 5, 0x83, 2, 64, 0, 0,
};

struct string_descriptor
{
	uint8_t length;
	uint8_t type;
	uint16_t text[];
};

#define STRING_DESCRIPTOR( name, value ) \
	static const struct string_descriptor name __attribute__( ( section( ".rodata" ) ) ) = { sizeof( value ), 3, value }

static const struct string_descriptor language __attribute__( ( section( ".rodata" ) ) ) = { 4, 3, { 0x0409 } };
STRING_DESCRIPTOR( manufacturer, u"Amronos" );
STRING_DESCRIPTOR( product, u"Qwiic + SPI/UART card" );
STRING_DESCRIPTOR( serial, u"A" );

static const struct descriptor_list_struct
{
	uint32_t lIndexValue;
	const uint8_t *addr;
	uint8_t length;
} descriptor_list[] = {
	{ 0x00000100, device_descriptor, sizeof( device_descriptor ) },
	{ 0x00000200, config_descriptor, sizeof( config_descriptor ) },
	{ 0x00000300, (const uint8_t *)&language, 4 },
	{ 0x04090301, (const uint8_t *)&manufacturer, sizeof( u"Amronos" ) },
	{ 0x04090302, (const uint8_t *)&product, sizeof( u"Qwiic + SPI/UART card" ) },
	{ 0x04090303, (const uint8_t *)&serial, sizeof( u"A" ) },
};
#define DESCRIPTOR_LIST_ENTRIES ( sizeof( descriptor_list ) / sizeof( descriptor_list[0] ) )
