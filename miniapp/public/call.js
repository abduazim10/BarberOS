// Берём номер из адреса (после #), оставляем только «+» и цифры и сразу открываем звонилку.
// Кнопка на странице — на случай, если браузер не открыл звонилку сам.
(function () {
  var phone = decodeURIComponent(location.hash.slice(1)).replace(/[^+\d]/g, "");
  if (!phone) return;
  document.getElementById("phone").textContent = phone;
  document.getElementById("call").href = "tel:" + phone;
  location.href = "tel:" + phone;
})();
