#include "ch32fun.h"
#include <stdio.h>
#include "fsusb.c"

// ch32fun's pin helpers only reach pins 0 to 15, so the helpers below use the extended port C registers.
#define SDA_PIN 18
#define SCL_PIN 19

static void set_mode( int pin, uint32_t mode )
{
	int shift = 4 * ( pin - 16 );
	GPIOC->CFGXR = ( GPIOC->CFGXR & ~( 0xf << shift ) ) | ( mode << shift );
}

static void release( int pin )
{
	set_mode( pin, GPIO_CFGLR_IN_FLOAT );
}

static void pull_low( int pin )
{
	GPIOC->BCR = 1 << pin;
	set_mode( pin, GPIO_CFGLR_OUT_10Mhz_PP );
}

static int is_high( int pin )
{
	return ( GPIOC->INDR >> pin ) & 1;
}

// Hardware I2C is broken on chips whose lot number has 0 as its fifth digit from the end, so static_i2c.h bit-bangs it.
#define DELAY1 Delay_Us( 2 );
#define DELAY2 Delay_Us( 4 );
#define DSCL_IHIGH release( SCL_PIN );
#define DSDA_IHIGH release( SDA_PIN );
#define DSDA_INPUT release( SDA_PIN );
#define DSCL_OUTPUT pull_low( SCL_PIN );
#define DSDA_OUTPUT pull_low( SDA_PIN );
#define READ_DSDA is_high( SDA_PIN )
#define I2CNEEDGETBYTE 0
#include "static_i2c.h"

static void scan( void )
{
	if ( !is_high( SDA_PIN ) || !is_high( SCL_PIN ) )
	{
		printf( "SDA or SCL is held low\r\n" );
		return;
	}

	int found = 0;
	for ( int address = 0x08; address < 0x78; address++ )
	{
		SendStart();
		int nack = SendByte( address << 1 );
		SendStop();
		if ( !nack )
		{
			printf( "0x%02x ", address );
			found++;
		}
	}
	printf( "%d found\r\n", found );
}

static void enter_bootloader( void )
{
	NVIC_DisableIRQ( USB_IRQn );
	AFIO->CTLR &= ~( UDP_PUE_MASK | UDM_PUE_MASK | USB_IOEN );
	Delay_Ms( 10 );
	funRebootToBootloader();
}

void HandleUSBInput( int length, uint8_t *data )
{
	if ( length == 1 && data[0] == 'b' ) enter_bootloader();
}

int main( void )
{
	SystemInit();
	funGpioInitAll();
	USBFSSetup();

	// SDA and SCL are also the debug pins. This second gives a WCH-Link time to attach.
	Delay_Ms( 1000 );
	AFIO->PCFR1 |= AFIO_PCFR1_SWJ_CFG_DISABLE;
	ConfigI2C();

	while ( 1 )
	{
		poll_input();
		scan();
		Delay_Ms( 1000 );
	}
}
