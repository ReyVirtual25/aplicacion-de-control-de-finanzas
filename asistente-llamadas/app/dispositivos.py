"""Muestra los microfonos y salidas de audio, para poner el nombre en config.json."""
import pyaudiowpatch as pyaudio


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


if __name__ == "__main__":
    main()
