"""Muestra microfonos, salidas de audio y las apps que usan el microfono,
para poner los nombres en config.json."""
import pyaudiowpatch as pyaudio

from .calldetect import mic_apps


def main():
    pa = pyaudio.PyAudio()
    api = pa.get_host_api_info_by_type(pyaudio.paWASAPI)
    print("\nMICROFONOS (para \"microfono\" en config.json):")
    for i in range(pa.get_device_count()):
        d = pa.get_device_info_by_index(i)
        if d["hostApi"] == api["index"] and d["maxInputChannels"] > 0 and not d.get("isLoopbackDevice"):
            mark = "  <- el de Windows" if i == api["defaultInputDevice"] else ""
            print(f"  {d['name']}{mark}")
    print("\nSALIDAS DE AUDIO (para \"salida_audio\" en config.json):")
    for d in pa.get_loopback_device_info_generator():
        print(f"  {d['name'].replace(' [Loopback]', '')}")
    pa.terminate()

    active, seen = mic_apps()
    print("\nAPPS QUE HAN USADO EL MICROFONO (para \"apps_llamada\" en config.json):")
    for app in seen:
        mark = "  <- USANDOLO AHORITA" if app in active else ""
        print(f"  {app}{mark}")
    print("\nTip: abre este archivo DURANTE una llamada de Lightspeed y busca la que diga")
    print("'USANDOLO AHORITA'. Pon una parte de ese nombre en \"apps_llamada\".")


if __name__ == "__main__":
    main()
