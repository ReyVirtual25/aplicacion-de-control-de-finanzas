using System.Globalization;
using System.Text.Json;

// ============================================================
//  CONTROL DE FINANZAS PERSONALES
//  - Registra ingresos y gastos
//  - Recordatorios de pagos (renta, luz, carro, seguro, etc.)
//  - Presupuesto por categoria con alertas
//  - Resumen del mes con la regla 50/30/20
// ============================================================

var app = new App();
app.Run();

class Movimiento
{
    public DateTime Fecha { get; set; }
    public decimal Monto { get; set; }
    public string Categoria { get; set; } = "";
    public string Descripcion { get; set; } = "";
    public bool EsIngreso { get; set; }
}

class PagoFijo
{
    public string Nombre { get; set; } = "";
    public decimal Monto { get; set; }
    public int DiaDelMes { get; set; }
    public string Categoria { get; set; } = "";
    public List<string> MesesPagados { get; set; } = new(); // formato "2026-12"
}

class Datos
{
    public List<Movimiento> Movimientos { get; set; } = new();
    public List<PagoFijo> Pagos { get; set; } = new();
    public Dictionary<string, decimal> Presupuesto { get; set; } = new();
}

class App
{
    // N = Necesidad (50%), G = Gusto (30%), A = Ahorro/Deuda extra (20%)
    static readonly Dictionary<string, char> Categorias = new()
    {
        ["Vivienda"] = 'N', ["Comida"] = 'N', ["Transporte"] = 'N', ["Servicios"] = 'N',
        ["Seguros"] = 'N', ["Salud"] = 'N', ["Deudas"] = 'N',
        ["Restaurantes"] = 'G', ["Entretenimiento"] = 'G', ["Compras"] = 'G', ["Otros"] = 'G',
        ["Ahorro"] = 'A',
    };

    readonly string archivo;
    Datos datos;

    public App()
    {
        var carpeta = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "ControlFinanzas");
        Directory.CreateDirectory(carpeta);
        archivo = Path.Combine(carpeta, "finanzas.json");
        datos = File.Exists(archivo)
            ? JsonSerializer.Deserialize<Datos>(File.ReadAllText(archivo)) ?? new Datos()
            : new Datos();
    }

    void Guardar() =>
        File.WriteAllText(archivo, JsonSerializer.Serialize(datos, new JsonSerializerOptions { WriteIndented = true }));

    static string MesActual => DateTime.Today.ToString("yyyy-MM");
    static string Dinero(decimal m) => m.ToString("C2", CultureInfo.GetCultureInfo("en-US"));

    public void Run()
    {
        MostrarRecordatorios();
        while (true)
        {
            Console.WriteLine();
            Console.WriteLine("========== CONTROL DE FINANZAS ==========");
            Console.WriteLine(" 1. Registrar gasto");
            Console.WriteLine(" 2. Registrar ingreso");
            Console.WriteLine(" 3. Ver resumen del mes");
            Console.WriteLine(" 4. Ver movimientos del mes");
            Console.WriteLine(" 5. Pagos fijos y recordatorios");
            Console.WriteLine(" 6. Presupuesto por categoria");
            Console.WriteLine(" 7. Consejos para controlar mis finanzas");
            Console.WriteLine(" 8. Borrar un movimiento");
            Console.WriteLine(" 0. Salir");
            switch (Pedir("Opcion"))
            {
                case "1": RegistrarMovimiento(false); break;
                case "2": RegistrarMovimiento(true); break;
                case "3": Resumen(); break;
                case "4": ListarMovimientos(); break;
                case "5": MenuPagos(); break;
                case "6": MenuPresupuesto(); break;
                case "7": Consejos(); break;
                case "8": BorrarMovimiento(); break;
                case "0": return;
                default: Console.WriteLine("Opcion no valida."); break;
            }
        }
    }

    // ---------------- RECORDATORIOS ----------------
    void MostrarRecordatorios()
    {
        var hoy = DateTime.Today;
        var avisos = new List<(string texto, ConsoleColor color)>();

        foreach (var p in datos.Pagos.Where(p => !p.MesesPagados.Contains(MesActual)))
        {
            int dia = Math.Min(p.DiaDelMes, DateTime.DaysInMonth(hoy.Year, hoy.Month));
            var vence = new DateTime(hoy.Year, hoy.Month, dia);
            int faltan = (vence - hoy).Days;
            if (faltan < 0)
                avisos.Add(($"VENCIDO: {p.Nombre} {Dinero(p.Monto)} (vencio el dia {dia})", ConsoleColor.Red));
            else if (faltan == 0)
                avisos.Add(($"HOY VENCE: {p.Nombre} {Dinero(p.Monto)}", ConsoleColor.Red));
            else if (faltan <= 7)
                avisos.Add(($"En {faltan} dia(s): {p.Nombre} {Dinero(p.Monto)} (dia {dia})", ConsoleColor.Yellow));
        }

        var gastosMes = GastosDelMes().GroupBy(m => m.Categoria).ToDictionary(g => g.Key, g => g.Sum(x => x.Monto));
        foreach (var (cat, limite) in datos.Presupuesto)
        {
            if (limite <= 0) continue;
            var gastado = gastosMes.GetValueOrDefault(cat);
            var pct = gastado / limite * 100;
            if (pct >= 100)
                avisos.Add(($"PRESUPUESTO EXCEDIDO en {cat}: {Dinero(gastado)} de {Dinero(limite)}", ConsoleColor.Red));
            else if (pct >= 80)
                avisos.Add(($"Cuidado, {cat} va en {pct:0}% del presupuesto ({Dinero(gastado)} de {Dinero(limite)})", ConsoleColor.Yellow));
        }

        Console.WriteLine();
        Console.WriteLine($"---------- RECORDATORIOS ({hoy:dd/MM/yyyy}) ----------");
        if (avisos.Count == 0)
        {
            Console.WriteLine("Todo al dia. No hay pagos pendientes en los proximos 7 dias.");
            return;
        }
        foreach (var (texto, color) in avisos)
        {
            Console.ForegroundColor = color;
            Console.WriteLine("  * " + texto);
        }
        Console.ResetColor();
    }

    // ---------------- MOVIMIENTOS ----------------
    void RegistrarMovimiento(bool esIngreso)
    {
        var monto = PedirMonto("Monto");
        string categoria = esIngreso ? "Ingreso" : ElegirCategoria();
        var desc = Pedir("Descripcion (ej. gasolina, cheque semanal)");
        var fechaTxt = Pedir("Fecha dd/mm/aaaa (Enter = hoy)");
        var fecha = DateTime.TryParseExact(fechaTxt, "dd/MM/yyyy", null, DateTimeStyles.None, out var f) ? f : DateTime.Today;

        datos.Movimientos.Add(new Movimiento { Fecha = fecha, Monto = monto, Categoria = categoria, Descripcion = desc, EsIngreso = esIngreso });
        Guardar();
        Console.WriteLine(esIngreso ? "Ingreso guardado." : "Gasto guardado.");

        if (!esIngreso && datos.Presupuesto.TryGetValue(categoria, out var limite) && limite > 0)
        {
            var gastado = GastosDelMes().Where(m => m.Categoria == categoria).Sum(m => m.Monto);
            var queda = limite - gastado;
            Console.ForegroundColor = queda < 0 ? ConsoleColor.Red : ConsoleColor.Green;
            Console.WriteLine(queda < 0
                ? $"Te pasaste del presupuesto de {categoria} por {Dinero(-queda)}."
                : $"Te quedan {Dinero(queda)} en {categoria} este mes.");
            Console.ResetColor();
        }
    }

    void ListarMovimientos()
    {
        var lista = MovimientosDelMes().OrderBy(m => m.Fecha).ToList();
        if (lista.Count == 0) { Console.WriteLine("No hay movimientos este mes."); return; }
        Console.WriteLine($"\n{"#",-4}{"Fecha",-12}{"Tipo",-9}{"Categoria",-17}{"Monto",12}  Descripcion");
        for (int i = 0; i < lista.Count; i++)
        {
            var m = lista[i];
            Console.ForegroundColor = m.EsIngreso ? ConsoleColor.Green : ConsoleColor.Gray;
            Console.WriteLine($"{i + 1,-4}{m.Fecha:dd/MM/yyyy}  {(m.EsIngreso ? "Ingreso" : "Gasto"),-9}{m.Categoria,-17}{Dinero(m.Monto),12}  {m.Descripcion}");
        }
        Console.ResetColor();
    }

    void BorrarMovimiento()
    {
        ListarMovimientos();
        var lista = MovimientosDelMes().OrderBy(m => m.Fecha).ToList();
        if (lista.Count == 0) return;
        if (int.TryParse(Pedir("Numero a borrar (Enter = cancelar)"), out var n) && n >= 1 && n <= lista.Count)
        {
            datos.Movimientos.Remove(lista[n - 1]);
            Guardar();
            Console.WriteLine("Borrado.");
        }
    }

    // ---------------- RESUMEN ----------------
    void Resumen()
    {
        var ingresos = MovimientosDelMes().Where(m => m.EsIngreso).Sum(m => m.Monto);
        var gastos = GastosDelMes().ToList();
        var totalGastos = gastos.Sum(m => m.Monto);
        var balance = ingresos - totalGastos;

        Console.WriteLine($"\n========== RESUMEN {DateTime.Today:MM/yyyy} ==========");
        Console.WriteLine($"Ingresos:  {Dinero(ingresos),14}");
        Console.WriteLine($"Gastos:    {Dinero(totalGastos),14}");
        Console.ForegroundColor = balance >= 0 ? ConsoleColor.Green : ConsoleColor.Red;
        Console.WriteLine($"Te queda:  {Dinero(balance),14}");
        Console.ResetColor();

        Console.WriteLine($"\n{"Categoria",-17}{"Gastado",12}{"Presupuesto",14}{"Queda",12}");
        foreach (var g in gastos.GroupBy(m => m.Categoria).OrderByDescending(g => g.Sum(x => x.Monto)))
        {
            var gastado = g.Sum(x => x.Monto);
            var tienePres = datos.Presupuesto.TryGetValue(g.Key, out var limite) && limite > 0;
            if (tienePres && gastado > limite) Console.ForegroundColor = ConsoleColor.Red;
            Console.WriteLine($"{g.Key,-17}{Dinero(gastado),12}{(tienePres ? Dinero(limite) : "-"),14}{(tienePres ? Dinero(limite - gastado) : "-"),12}");
            Console.ResetColor();
        }

        // Pagos fijos pendientes
        var pendientes = datos.Pagos.Where(p => !p.MesesPagados.Contains(MesActual)).ToList();
        if (pendientes.Count > 0)
        {
            var totalPend = pendientes.Sum(p => p.Monto);
            Console.WriteLine($"\nPagos fijos pendientes este mes: {Dinero(totalPend)}");
            Console.WriteLine($"Lo que realmente te queda despues de pagarlos: {Dinero(balance - totalPend)}");
        }

        // Regla 50/30/20
        if (ingresos > 0)
        {
            decimal Suma(char tipo) => gastos.Where(m => Categorias.GetValueOrDefault(m.Categoria, 'G') == tipo).Sum(m => m.Monto);
            var nec = Suma('N'); var gus = Suma('G'); var aho = Suma('A') + Math.Max(0, balance);
            Console.WriteLine("\n---------- REGLA 50/30/20 ----------");
            Linea("Necesidades", nec, ingresos, 50, true);
            Linea("Gustos", gus, ingresos, 30, true);
            Linea("Ahorro", aho, ingresos, 20, false);
        }
    }

    static void Linea(string nombre, decimal monto, decimal ingresos, int meta, bool esMaximo)
    {
        var pct = monto / ingresos * 100;
        bool bien = esMaximo ? pct <= meta : pct >= meta;
        Console.ForegroundColor = bien ? ConsoleColor.Green : ConsoleColor.Yellow;
        Console.WriteLine($"{nombre,-13}{Dinero(monto),12}  {pct,5:0}%  (meta {(esMaximo ? "max" : "min")} {meta}% = {Dinero(ingresos * meta / 100)})");
        Console.ResetColor();
    }

    // ---------------- PAGOS FIJOS ----------------
    void MenuPagos()
    {
        while (true)
        {
            Console.WriteLine("\n---------- PAGOS FIJOS ----------");
            for (int i = 0; i < datos.Pagos.Count; i++)
            {
                var p = datos.Pagos[i];
                var estado = p.MesesPagados.Contains(MesActual) ? "PAGADO" : "Pendiente";
                Console.WriteLine($" {i + 1}. {p.Nombre,-20} {Dinero(p.Monto),12}  dia {p.DiaDelMes,2}  [{estado}]");
            }
            if (datos.Pagos.Count == 0) Console.WriteLine(" (No tienes pagos fijos todavia)");
            Console.WriteLine("\n a. Agregar pago   m. Marcar como pagado   b. Borrar pago   r. Ver recordatorios   0. Volver");
            switch (Pedir("Opcion").ToLower())
            {
                case "a":
                    var pago = new PagoFijo
                    {
                        Nombre = Pedir("Nombre (ej. Renta, Luz, Seguro del carro)"),
                        Monto = PedirMonto("Monto"),
                        DiaDelMes = PedirEntero("Dia del mes que vence (1-31)", 1, 31),
                        Categoria = ElegirCategoria(),
                    };
                    datos.Pagos.Add(pago);
                    Guardar();
                    Console.WriteLine("Pago agregado. Te avisare 7 dias antes.");
                    break;
                case "m":
                    if (datos.Pagos.Count == 0) break;
                    var p1 = datos.Pagos[PedirEntero("Numero del pago", 1, datos.Pagos.Count) - 1];
                    if (!p1.MesesPagados.Contains(MesActual))
                    {
                        p1.MesesPagados.Add(MesActual);
                        datos.Movimientos.Add(new Movimiento { Fecha = DateTime.Today, Monto = p1.Monto, Categoria = p1.Categoria, Descripcion = p1.Nombre });
                        Guardar();
                        Console.WriteLine($"{p1.Nombre} marcado como pagado y registrado como gasto.");
                    }
                    break;
                case "b":
                    if (datos.Pagos.Count == 0) break;
                    datos.Pagos.RemoveAt(PedirEntero("Numero del pago", 1, datos.Pagos.Count) - 1);
                    Guardar();
                    Console.WriteLine("Pago borrado.");
                    break;
                case "r": MostrarRecordatorios(); break;
                case "0": return;
            }
        }
    }

    // ---------------- PRESUPUESTO ----------------
    void MenuPresupuesto()
    {
        Console.WriteLine("\n---------- PRESUPUESTO MENSUAL ----------");
        foreach (var cat in Categorias.Keys)
            Console.WriteLine($" {cat,-17}{(datos.Presupuesto.TryGetValue(cat, out var v) ? Dinero(v) : "-"),12}");

        Console.WriteLine("\n 1. Poner limite a una categoria");
        Console.WriteLine(" 2. Calcular presupuesto sugerido segun mi ingreso (50/30/20)");
        Console.WriteLine(" 0. Volver");
        switch (Pedir("Opcion"))
        {
            case "1":
                var cat = ElegirCategoria();
                datos.Presupuesto[cat] = PedirMonto($"Limite mensual para {cat}");
                Guardar();
                Console.WriteLine("Guardado.");
                break;
            case "2":
                var ingreso = PedirMonto("Tu ingreso mensual neto (lo que te cae despues de impuestos)");
                Console.WriteLine($"\n Necesidades (50%): {Dinero(ingreso * 0.50m)}  -> renta, comida, luz, carro, seguros, deudas minimas");
                Console.WriteLine($" Gustos      (30%): {Dinero(ingreso * 0.30m)}  -> restaurantes, salidas, compras, streaming");
                Console.WriteLine($" Ahorro      (20%): {Dinero(ingreso * 0.20m)}  -> fondo de emergencia, retiro, pagar deudas extra");
                Console.WriteLine($"\n Fondo de emergencia meta (3 meses de necesidades): {Dinero(ingreso * 0.50m * 3)}");
                if (Pedir("Guardar 'Ahorro' con ese 20% como meta? (s/n)").ToLower() == "s")
                {
                    datos.Presupuesto["Ahorro"] = ingreso * 0.20m;
                    Guardar();
                    Console.WriteLine("Guardado.");
                }
                break;
        }
    }

    // ---------------- CONSEJOS ----------------
    static void Consejos()
    {
        Console.WriteLine("""

        ---------- COMO CONTROLAR TUS FINANZAS ----------
         1. Anota TODO lo que gastas, aunque sea un cafe. Lo que no se mide, no se controla.
         2. Pagate primero: el dia que cobras, separa el ahorro ANTES de gastar.
         3. Regla 50/30/20: 50% necesidades, 30% gustos, 20% ahorro.
         4. Fondo de emergencia: primero $1,000, luego 3 a 6 meses de gastos basicos.
         5. Deudas: paga el minimo en todas y todo lo extra a la de interes mas alto.
         6. Revisa tus suscripciones cada mes. Cancela lo que no uses.
         7. Antes de comprar algo que no planeaste, espera 48 horas.
         8. Pon tus pagos fijos aqui para que no se te pase ninguno (evitas recargos).
         9. Revisa este resumen cada domingo. 10 minutos a la semana hacen la diferencia.
        10. Compara seguros de auto y casa cada renovacion. Ahi se ahorra bastante.
        """);
    }

    // ---------------- UTILIDADES ----------------
    IEnumerable<Movimiento> MovimientosDelMes() =>
        datos.Movimientos.Where(m => m.Fecha.Year == DateTime.Today.Year && m.Fecha.Month == DateTime.Today.Month);

    IEnumerable<Movimiento> GastosDelMes() => MovimientosDelMes().Where(m => !m.EsIngreso);

    static string ElegirCategoria()
    {
        var lista = Categorias.Keys.ToList();
        for (int i = 0; i < lista.Count; i++)
            Console.Write($"{i + 1}.{lista[i]}  " + ((i + 1) % 4 == 0 ? "\n" : ""));
        Console.WriteLine();
        return lista[PedirEntero("Categoria", 1, lista.Count) - 1];
    }

    static string Pedir(string texto)
    {
        Console.Write($"{texto}: ");
        return (Console.ReadLine() ?? "0").Trim();
    }

    static decimal PedirMonto(string texto)
    {
        while (true)
        {
            var t = Pedir(texto).Replace("$", "").Replace(",", "");
            if (decimal.TryParse(t, NumberStyles.Number, CultureInfo.InvariantCulture, out var m) && m >= 0) return m;
            Console.WriteLine("Escribe un numero valido, ej. 150.75");
        }
    }

    static int PedirEntero(string texto, int min, int max)
    {
        while (true)
        {
            if (int.TryParse(Pedir(texto), out var n) && n >= min && n <= max) return n;
            Console.WriteLine($"Escribe un numero entre {min} y {max}.");
        }
    }
}
