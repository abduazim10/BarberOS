/*
 * Сайт SalonOS: линия под шапкой, раскрытие вопросов и «мост» из Instagram в Telegram.
 * Движение главной — в landing.js. Без скрипта всё тоже работает: кнопка ведёт на https://t.me/<бот>?start=...
 */
(function () {
  "use strict";

  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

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
