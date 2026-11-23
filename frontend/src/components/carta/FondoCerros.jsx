import { useRef } from "react";
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

// La barra superior es `sticky`: sin este desfase, "top top" dispara cuando ya tapó los primeros píxeles.
const ALTURA_NAVBAR_STICKY = 72;

/**
 * Fondo de marca (con parallax opcional atado al scroll, desactivado con prefers-reduced-motion): degradado cálido con el paisaje de cerros andinos (SVG propio). Se usa detrás de los paneles
 * de platos cuando la sede tiene menos de 3 con foto, para que no queden sobre un fondo vacío.
 */
export function FondoCerros({ parallax = false }) {
  const raiz = useRef(null);
  const brillos = useRef(null);
  const lejos = useRef(null);
  const medios = useRef(null);
  const cerca = useRef(null);

  useGSAP(
    () => {
      if (!parallax || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
      const scrollTrigger = { trigger: raiz.current, start: `top top+=${ALTURA_NAVBAR_STICKY}`, end: () => `+=${window.innerHeight}`, scrub: true };
      gsap.to(brillos.current, { yPercent: 60, ease: "none", scrollTrigger });
      gsap.to(lejos.current, { yPercent: 30, ease: "none", scrollTrigger });
      gsap.to(medios.current, { yPercent: 18, ease: "none", scrollTrigger });
      gsap.to(cerca.current, { yPercent: 8, ease: "none", scrollTrigger });
    },
    { scope: raiz, dependencies: [parallax] }
  );

  return (
    <div ref={raiz} className="absolute inset-0 overflow-hidden bg-gradient-to-b from-[#2E1C12] via-[#5a2f1c] to-[#c4742f]" aria-hidden="true">
      <div className="absolute inset-x-0 -top-[10%] h-[125%]">
  {/* Sol y brillos: la capa más lejana */}
  <div ref={brillos} className="absolute inset-0">
    <div className="absolute right-[12%] top-[16%] h-40 w-40 rounded-full bg-brand-gold/25 blur-2xl" />
    <div className="absolute right-[15%] top-[22%] h-16 w-16 rounded-full bg-brand-gold shadow-[0_0_60px_20px_rgba(224,168,74,0.35)]" />
    <div className="absolute -left-16 bottom-1/4 h-64 w-64 rounded-full bg-brand-wood/20 blur-3xl" />
  </div>
  {/* Cerros lejanos con nieve */}
  <svg ref={lejos} className="absolute inset-x-0 bottom-0 h-[78%] w-full" viewBox="0 0 1440 320" preserveAspectRatio="xMidYMax slice" focusable="false">
    <path fill="#7d4a2e" opacity="0.9" d="M0 320V190l110-72 90 52 130-110 120 90 110-60 140 80 120-100 120 80 140-90 110 90 120-50 110 70v220z" />
    <g fill="#FBF3E6" opacity="0.55">
      <path d="M300 92 330 60l34 36-16-8-18 14-16-12z" />
      <path d="M808 92 840 50l36 40-18-8-18 14-18-12z" />
      <path d="M1070 82 1100 50l30 34-14-6-16 12-14-10z" />
    </g>
  </svg>
  {/* Cerros medios */}
  <svg ref={medios} className="absolute inset-x-0 bottom-0 h-[58%] w-full" viewBox="0 0 1440 260" preserveAspectRatio="xMidYMax slice" focusable="false">
    <path fill="#a85d2a" opacity="0.95" d="M0 260V150C90 110 160 60 260 90s170 90 270 50 150-90 260-60 160 80 270 60 160-70 250-30 130 50 130 50v200z" />
    <path fill="none" stroke="#E0A84A" strokeOpacity="0.22" strokeWidth="2" d="M0 150C90 110 160 60 260 90s170 90 270 50 150-90 260-60 160 80 270 60 160-70 250-30 130 50 130 50" />
  </svg>
  {/* Cerros cercanos con andenes (terrazas de cultivo) */}
  <svg ref={cerca} className="absolute inset-x-0 bottom-0 h-[40%] w-full" viewBox="0 0 1440 180" preserveAspectRatio="xMidYMax slice" focusable="false">
    <path fill="#6e3718" d="M0 180V110C140 70 260 40 400 80s260 70 400 20 260-50 380-10 180 30 260 0v80z" />
    <g fill="none" stroke="#B9773A" strokeOpacity="0.28" strokeWidth="2">
      <path d="M0 128C140 90 260 62 400 100s260 66 400 18 260-44 380-8 180 26 260 0" />
      <path d="M0 148C150 116 270 92 410 124s260 56 400 14 250-38 370-6 190 22 260 2" />
      <path d="M0 166C160 140 280 120 420 146s250 44 390 10 250-30 370-4 200 18 260 4" />
    </g>
  </svg>
  {/* Primer plano: la silueta más oscura */}
  <svg className="absolute inset-x-0 bottom-0 h-[22%] w-full" viewBox="0 0 1440 100" preserveAspectRatio="xMidYMax slice" focusable="false">
    <path fill="#2E1C12" d="M0 100V60C180 30 330 20 500 46s300 30 460 4 330-30 480 8v42z" />
  </svg>

      </div>
    </div>
  );
}
