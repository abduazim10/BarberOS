/*
 * Движение на главной: GSAP + ScrollTrigger и плавная прокрутка Lenis (static/web/libs).
 * Без скрипта или при «уменьшить движение» страница такая же, только неподвижная.
 */
(function () {
  "use strict";
  if (!window.gsap || !window.ScrollTrigger) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  gsap.registerPlugin(ScrollTrigger);
  if (window.Lenis) {
    // Lenis идёт от тикера GSAP: один кадр на всё.
    var lenis = new Lenis({ autoRaf: false, anchors: true });
    lenis.on("scroll", ScrollTrigger.update);
    gsap.ticker.add(function (time) { lenis.raf(time * 1000); });
    gsap.ticker.lagSmoothing(0);
  }

  // Переписка с ботом приходит сообщение за сообщением.
  gsap.from("[data-chat] .chat__item", {
    y: 26,
    scale: 0.96,
    autoAlpha: 0,
    transformOrigin: "0% 100%",
    duration: 0.55,
    ease: "power3.out",
    stagger: 0.32,
    scrollTrigger: { trigger: "[data-chat]", start: "top 68%", once: true },
  });

  // Четыре экрана поднимаются по очереди вместе с прокруткой.
  gsap.from("[data-looks] .look__phone", {
    y: function (index) { return 90 + index * 60; },
    ease: "none",
    scrollTrigger: { trigger: "[data-looks]", start: "top bottom", end: "top 30%", scrub: 0.6 },
  });

  gsap.fromTo("[data-cta] .cta__mark", { yPercent: 14 }, {
    yPercent: -8,
    ease: "none",
    scrollTrigger: { trigger: "[data-cta]", start: "top bottom", end: "bottom top", scrub: 0.6 },
  });
})();
