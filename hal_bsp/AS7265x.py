import smbus2
import time
import struct

class AS7265x:
    # --- DIRECCIONES Y REGISTROS (Basado en SparkFun_AS7265X.h) ---
    AS7265X_ADDR = 0x49
    
    # Registros Físicos
    STATUS_REG = 0x00
    WRITE_REG  = 0x01
    READ_REG   = 0x02

    # Flags
    TX_VALID = 0x02
    RX_VALID = 0x01

    # Registros Virtuales
    REG_CONFIG            = 0x04
    REG_INTEGRATION_TIME  = 0x05
    REG_LED_CONFIG        = 0x07
    REG_DEV_SELECT        = 0x4F
    
    # Dirección base de datos calibrados
    REG_CAL_R_G_A         = 0x14 

    # Constantes de Configuración
    GAIN_64X = 0b11
    MODE_6CHAN_ONE_SHOT = 0b11
    
    LED_WHITE = 0x00
    LED_IR    = 0x01
    LED_UV    = 0x02

    def __init__(self, bus_id=1):
        self.bus = smbus2.SMBus(bus_id)
        self.address = self.AS7265X_ADDR

    # --- LOW LEVEL: I2C Físico ---
    def _i2c_read(self, reg):
        try:
            return self.bus.read_byte_data(self.address, reg)
        except:
            return 0

    def _i2c_write(self, reg, val):
        try:
            self.bus.write_byte_data(self.address, reg, val)
        except:
            pass

    # --- CORE: Acceso Virtual (Lógica idéntica al .cpp) ---
    def virtual_read(self, virtual_addr):
        status = self._i2c_read(self.STATUS_REG)
        if (status & self.RX_VALID):
            self._i2c_read(self.READ_REG)

        if not self._wait_for_tx(): 
            print(f"[WARN] virtual_read timeout TX addr={hex(virtual_addr)}")
            return None  # None es más honesto que 0 — permite detectar fallos

        self._i2c_write(self.WRITE_REG, virtual_addr)

        if not self._wait_for_rx():
            print(f"[WARN] virtual_read timeout RX addr={hex(virtual_addr)}")
            return None

        return self._i2c_read(self.READ_REG)

    def virtual_write(self, virtual_addr, data):
        # 1. Esperar TX libre
        if not self._wait_for_tx(): return

        # 2. Escribir dirección de escritura (Bit 7 = 1)
        self._i2c_write(self.WRITE_REG, virtual_addr | 0x80)

        # 3. Esperar TX libre de nuevo
        if not self._wait_for_tx(): return

        # 4. Escribir el dato
        self._i2c_write(self.WRITE_REG, data)

    def _wait_for_tx(self):
        timeout = time.time() + 0.2
        while (self._i2c_read(self.STATUS_REG) & self.TX_VALID):
            if time.time() > timeout: return False
            time.sleep(0.001)
        return True

    def _wait_for_rx(self):
        timeout = time.time() + 0.2
        while not (self._i2c_read(self.STATUS_REG) & self.RX_VALID):
            if time.time() > timeout: return False
            time.sleep(0.001)
        return True

    # --- CONTROL ---
    def select_device(self, device):
        # El .cpp dice explícitamente: "Overwrite whatever is there"
        self.virtual_write(self.REG_DEV_SELECT, device)

    def set_gain(self, gain):
        val = self.virtual_read(self.REG_CONFIG)
        if val is None: return
        val &= 0b11001111
        val |= (gain << 4)
        self.virtual_write(self.REG_CONFIG, val)

    def set_measurement_mode(self, mode):
        val = self.virtual_read(self.REG_CONFIG)
        if val is None: return
        val &= 0b11110011
        val |= (mode << 2)
        self.virtual_write(self.REG_CONFIG, val)

    # --- INICIALIZACIÓN (Réplica de begin() en .cpp) ---
    def begin(self):
        # 1. Soft Reset
        self.virtual_write(self.REG_CONFIG, 0x80)
        time.sleep(0.8) # El sensor tarda en revivir

        # 2. Verificar Esclavos (Lógica del .cpp línea 44)
        # Bits 4 y 5 del registro 0x4F indican si los esclavos responden
        dev_ctrl = self.virtual_read(self.REG_DEV_SELECT)
        if dev_ctrl is None:
            print("[WARN] No se pudo leer DEV_SELECT — sensor no responde tras reset.")
        else:
            print(f"[DEBUG] Estado de conexión (DEV_SELECT): {bin(dev_ctrl)}")
            if (dev_ctrl & 0b00110000) == 0:
                print("Warning: El Master no detecta a los sensores esclavos.")
                print("   -> Revisa el cable plano pequeñito entre los sensores.")
        
        # 3. Configuración en orden
        self.disable_bulb(self.LED_WHITE)
        self.disable_bulb(self.LED_IR)
        self.disable_bulb(self.LED_UV)
        self.disable_indicator()
        
        self.virtual_write(self.REG_INTEGRATION_TIME, 49) # 140ms
        self.set_gain(self.GAIN_64X) # 64x (Ahora sí se guarda bien)
        self.set_measurement_mode(self.MODE_6CHAN_ONE_SHOT)
        dev_ctrl = self.virtual_read(self.REG_DEV_SELECT)
        if dev_ctrl is None:
            print("[WARN] No se pudo leer DEV_SELECT — sensor no responde tras reset.")
            return False
        print("AS7265x Inicializado correctamente.")
        return True

    # --- MEDICIÓN ---
    def take_measurements(self):
        self.set_measurement_mode(self.MODE_6CHAN_ONE_SHOT)

        timeout = time.time() + 1.0
        while True:
            val = self.virtual_read(self.REG_CONFIG)
            if val is not None and (val & 0x02):   # bit 1 = DATA_RDY
                break
            if time.time() > timeout:
                print("Warning: timeout esperando Data Ready")
                return False
            time.sleep(0.01)
        return True

    def get_calibrated_value(self, base_addr, device):
        # select_device dentro de esta función garantiza que el dispositivo
        # correcto esté activo durante TODAS las lecturas de los 4 bytes
        self.select_device(device)

        b0 = self.virtual_read(base_addr + 0)
        b1 = self.virtual_read(base_addr + 1)
        b2 = self.virtual_read(base_addr + 2)
        b3 = self.virtual_read(base_addr + 3)

        return struct.unpack('>f', struct.pack('BBBB', b0, b1, b2, b3))[0]

    def get_all_outputs(self):
        # Devuelve diccionario limpio
        data = {}
        # NIR (Master - Dev 0)
        data['R'] = self.get_calibrated_value(self.REG_CAL_R_G_A, 0)
        data['S'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 4, 0)
        data['T'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 8, 0)
        data['U'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 12, 0)
        data['V'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 16, 0)
        data['W'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 20, 0)
        
        # Visible (Slave 1 - Dev 1)
        data['G'] = self.get_calibrated_value(self.REG_CAL_R_G_A, 1)
        data['H'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 4, 1)
        data['I'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 8, 1)
        data['J'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 12, 1)
        data['K'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 16, 1)
        data['L'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 20, 1)
        
        # UV (Slave 2 - Dev 2)
        data['A'] = self.get_calibrated_value(self.REG_CAL_R_G_A, 2)
        data['B'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 4, 2)
        data['C'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 8, 2)
        data['D'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 12, 2)
        data['E'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 16, 2)
        data['F'] = self.get_calibrated_value(self.REG_CAL_R_G_A + 20, 2)
        return data

    def disable_indicator(self):
        self.select_device(0)
        val = self.virtual_read(self.REG_LED_CONFIG)
        # Enmascarar explícitamente a 8 bits
        val = val & 0b11111110  # Apaga bit 0 (STAT)
        val = val & 0xFF         # Garantizar 8 bits
        self.virtual_write(self.REG_LED_CONFIG, val)

    def enable_indicator(self):
        self.select_device(0)
        val = self.virtual_read(self.REG_LED_CONFIG)
        # Encender Bit 0 (STAT)
        val |= 0b00000001
        self.virtual_write(self.REG_LED_CONFIG, val)

    def disable_bulb(self, led):
        device = 0
        if led == self.LED_IR: device = 1
        elif led == self.LED_UV:  device = 2

        self.select_device(device)
        val = self.virtual_read(self.REG_LED_CONFIG)
        if val is None:
            print(f"[WARN] disable_bulb: no se pudo leer LED_CONFIG para led={led}")
            return
        val = val & 0b11110111
        val = val & 0xFF
        self.virtual_write(self.REG_LED_CONFIG, val)
        
    def enable_bulb(self, led_type):
        # Mapeo de LEDs a Dispositivos (Basado en el C++ oficial)
        # White = Device 0 (Visible)
        # IR    = Device 1 (NIR/Master)
        # UV    = Device 2 (UV)
        device = 0
        if led_type == self.LED_IR: device = 1
        elif led_type == self.LED_UV:    device = 2
        
        self.select_device(device)

        val = self.virtual_read(self.REG_LED_CONFIG)
        if val is None:
            print(f"[WARN] enable_bulb: no se pudo leer LED_CONFIG para led={led_type}")
            return
        val |= (1 << 3)
        self.virtual_write(self.REG_LED_CONFIG, val)

    def set_bulb_current(self, current, led_type):
        # Corriente:
        # 0 = 12.5mA
        # 1 = 25mA
        # 2 = 50mA
        # 3 = 100mA
        if current > 3: current = 3

        device = 0
        if led_type == self.LED_WHITE: device = 1
        elif led_type == self.LED_UV:    device = 2

        self.select_device(device)

        # Leer registro
        val = self.virtual_read(self.REG_LED_CONFIG)
        # Limpiar bits 4 y 5 (ICL_DRV)
        val &= 0b11001111
        # Poner nueva corriente
        val |= (current << 4)
        self.virtual_write(self.REG_LED_CONFIG, val)

                

        

