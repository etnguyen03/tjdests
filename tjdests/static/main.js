function setupDropdown(select) {
    if (!window.TomSelect || select.tomselect) return;
    const search = select.dataset.dropdownSearch ||
        ({college: 'Search colleges…', exam_type: 'Search exams…'}[select.name] || 'Search options…');
    const picker = new TomSelect(select, {
        allowEmptyOption: !select.required,
        plugins: ['change_listener', 'dropdown_input'],
        placeholder: search,
        controlInput: '<input type="search" autocomplete="off" aria-label="Search options">',
        sortField: [{field: '$score', direction: 'desc'}, {field: '$order', direction: 'asc'}],
    });
    picker.wrapper.classList.add('app-dropdown');
    let wasOpen = false;
    picker.control.addEventListener('pointerdown', () => { wasOpen = picker.isOpen; }, true);
    picker.control.addEventListener('click', (event) => {
        if (!(event.detail === 0 ? picker.isOpen : wasOpen)) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        picker.close();
    }, true);
}

$(document).ready(function(){
    document.querySelectorAll('select:not([data-native-select])').forEach((select) => {
        if (!select.closest('[data-profile-draft]')) setupDropdown(select);
    });
    $(function () {
      $('[data-toggle="tooltip"]').tooltip()
    })

    $("#id_publish_data").not("[data-profile-draft] input").change(function () {
        if (this.checked) {
            var confirmreturn = confirm("You have indicated that you wish to publicize the data that you have entered. " +
                "Note that any current and future TJHSST student will be able to view your data. You may unpublish your data at any time.\n\n" +
                "By selecting the affirmative answer below, you declare that all data that you have entered and " +
                "will enter in the future is accurate to the best of your belief. ")
            $(this).prop("checked", confirmreturn)
        }
    })

    if (!$("#id_biography").length) return;

    function characterCount() {
        return $("#id_biography").val().length.toString() + "/1500 characters";
    }

    $("#div_id_biography").append("<small id=\"count\" class=\"form-text text-muted\"></small>");
    $("#count").text(characterCount());

    $("#id_biography").on("input", function(){
        $("#count").text(characterCount());
    });
})
