// Shows only the settings of the email service chosen in the EMAIL_SERVICE
// dropdown on the Constance settings page. The dropdown's
// data-email-service-fields attribute maps each service to its settings.
// Hidden settings are still submitted, so saving leaves them unchanged.
'use strict';

document.addEventListener('DOMContentLoaded', function () {
  var dropdown = document.querySelector('select[data-email-service-fields]');
  if (!dropdown) {
    return;
  }
  var fieldsByService = JSON.parse(dropdown.dataset.emailServiceFields);

  function showChosenService() {
    Object.keys(fieldsByService).forEach(function (service) {
      fieldsByService[service].forEach(function (name) {
        var field = document.querySelector('[name="' + name + '"]');
        var row = field && field.closest('tr');
        // A setting the page could not save stays in view, so it can be fixed.
        if (row && !row.querySelector('.errorlist')) {
          row.style.display = service === dropdown.value ? '' : 'none';
        }
      });
    });
  }

  dropdown.addEventListener('change', showChosenService);
  // Constance's "Reset to default" links set the value without a change event.
  // Its handler sits lower down, on #content-main, so it has already run.
  document.addEventListener('click', function (event) {
    if (event.target.closest('.reset-link')) {
      showChosenService();
    }
  });
  showChosenService();
});
