export function Footer() {
  return (
    <footer className="mt-auto border-t border-brand-gold bg-brand-ink text-brand-cream/85">
      <div className="max-w-[1320px] mx-auto px-[22px] sm:px-[34px] lg:px-12 py-8">
        <div className="flex flex-col md:flex-row items-center justify-center gap-4 text-center">
          <div className="flex items-center gap-3">
            <img src="/brand/logo-43.png" srcSet="/brand/logo-43.png 1x, /brand/logo-86.png 2x" width="43" height="43" alt="Raíz Andina" className="h-[43px] w-[43px] rounded-full" />
            <span className="font-display font-semibold text-brand-cream">Raíz Andina</span>
          </div>
          <p className="max-w-[20rem] text-sm text-center sm:max-w-none">
            Comida criolla con sabor andino · Ayacucho, Perú
          </p>
        </div>
      </div>
    </footer>
  );
}
