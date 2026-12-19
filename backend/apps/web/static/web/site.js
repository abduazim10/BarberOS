/*
 * Сайт BarberOS: появление блоков при прокрутке, тень шапки и «мост» из Instagram в Telegram.
 * Без скрипта всё тоже работает: блоки видны сразу, кнопка ведёт на https://t.me/<бот>?start=...
 */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // --- Появление блоков ----------------------------------------------------------------
  // То, что уже на экране, показываем сразу — до включения анимаций, чтобы ничего не мигало.
  var blocks = Array.prototype.slice.call(document.querySelectorAll("[data-reveal]"));
  var viewport = window.innerHeight || document.documentElement.clientHeight;
  blocks.forEach(function (block) {
    if (block.getBoundingClientRect().top < viewport * 0.92) block.classList.add("is-visible");
  });
  if ("IntersectionObserver" in window && !reduceMotion) {
    document.documentElement.classList.add("js");
    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      },
      { rootMargin: "0px 0px -8% 0px" }
    );
    blocks.forEach(function (block, index) {
      if (block.classList.contains("is-visible")) return;
      // Соседние карточки появляются чуть по очереди.
      block.style.transitionDelay = (index % 4) * 70 + "ms";
      observer.observe(block);
    });
  }

  // --- Шапка и нижняя кнопка записи ----------------------------------------------------------
  var nav = document.querySelector("[data-nav]");
  var sticky = document.querySelector("[data-sticky-book]");
  var mainBook = document.querySelector("[data-book] [data-book-link]");
  function onScroll() {
    if (nav) nav.classList.toggle("is-scrolled", window.scrollY > 8);
    if (sticky && mainBook) {
      // Нижняя кнопка появляется, когда основная кнопка ушла за верх экрана.
      sticky.classList.toggle("is-shown", mainBook.getBoundingClientRect().bottom < 0);
    }
  }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  // --- Частые вопросы: ответ плавно раскрывается и сворачивается ------------------------------
  // <details> сам по себе открывается рывком. Перехватываем нажатие и меняем высоту ответа
  // анимацией; без JavaScript и при «уменьшить движение» остаётся обычное поведение.
  if (!reduceMotion) {
    Array.prototype.forEach.call(document.querySelectorAll(".faq details"), function (item) {
      var summary = item.querySelector("summary");
      var answer = item.querySelector(".faq__answer");
      if (!summary || !answer || !answer.animate) return;
      var animation = null;

      summary.addEventListener("click", function (event) {
        event.preventDefault();
        var opening = !item.open || item.classList.contains("is-closing");
        // Начинаем с текущей высоты: если нажали посреди анимации, движение просто развернётся.
        // У закрытого <details> браузер может сообщать полную высоту ответа — тогда начинаем с нуля.
        var fromHeight = item.open ? answer.getBoundingClientRect().height : 0;
        var fromOpacity = item.open ? getComputedStyle(answer).opacity : "0";
        if (animation) animation.cancel();

        var toHeight = 0;
        if (opening) {
          item.classList.remove("is-closing");
          item.open = true;
          toHeight = answer.scrollHeight;
        } else {
          item.classList.add("is-closing");
        }
        animation = answer.animate(
          [
            { height: fromHeight + "px", opacity: fromOpacity },
            { height: toHeight + "px", opacity: opening ? 1 : 0 },
          ],
          { duration: 320, easing: "cubic-bezier(0.2, 0.7, 0.2, 1)" }
        );
        animation.onfinish = function () {
          animation = null;
          if (!opening) {
            item.open = false;
            item.classList.remove("is-closing");
          }
        };
      });
    });
  }

  // --- Мост из Instagram в Telegram ------------------------------------------------------
  // Встроенные браузеры Instagram и Facebook часто не открывают ссылки t.me. На Android
  // открываем Telegram напрямую (intent://), на iPhone показываем подсказку и запасные кнопки.
  var book = document.querySelector("[data-book]");
  if (!book) return;
  var bot = book.getAttribute("data-bot");
  var start = book.getAttribute("data-start");
  var webUrl = "https://t.me/" + bot + "?start=" + start;
  var ua = navigator.userAgent || "";
  var inApp = /Instagram|FBAN|FBAV|FB_IAB|Threads/i.test(ua);
  var android = /Android/i.test(ua);

  if (inApp) {
    var hint = book.querySelector("[data-inapp]");
    if (hint) hint.hidden = false;
    if (android) {
      var intent =
        "intent://resolve?domain=" + encodeURIComponent(bot) + "&start=" + encodeURIComponent(start) +
        "#Intent;scheme=tg;package=org.telegram.messenger;S.browser_fallback_url=" + encodeURIComponent(webUrl) + ";end";
      Array.prototype.forEach.call(document.querySelectorAll("[data-book-link]"), function (link) {
        link.setAttribute("href", intent);
      });
    }
  }

  var copyButton = book.querySelector("[data-copy]");
  if (copyButton) {
    copyButton.addEventListener("click", function () {
      var text = copyButton.getAttribute("data-copy");
      var done = function () { copyButton.textContent = book.getAttribute("data-copied"); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () { window.prompt("", text); });
      } else {
        window.prompt("", text);
      }
    });
  }
})();
