const $ = selector => document.querySelector(selector);
for (const button of document.querySelectorAll('.reveal')) {
  const field = button.previousElementSibling;
  button.onclick = () => {
    const show = field.type === 'password';
    field.type = show ? 'text' : 'password';
    button.setAttribute('aria-label', show ? 'Ẩn mật khẩu' : 'Hiện mật khẩu');
    button.setAttribute('aria-pressed', show);
  };
  const meter = field.parentElement.nextElementSibling;
  if (meter?.matches('.meter')) field.oninput = () => {
    const length = [...field.value].length;
    const bytes = new TextEncoder().encode(field.value).length;
    const valid = length >= 15 && bytes <= 72 && field.value.trim();
    meter.textContent = (valid ? '✓ Đạt' : 'Chưa đạt') + ' · ' + length + '/15 ký tự tối thiểu · ' + bytes + '/72 byte';
    meter.classList.toggle('valid', Boolean(valid));
  };
}

if ($('#editor')) {
  const editor = $('#editor'), dialog = $('dialog'), content = $('#content');
  const cards = [...document.querySelectorAll('article')];
  const normalize = text => text.normalize('NFC').toLocaleLowerCase('vi');
  function filter() {
    const pinned = $('#filter').getAttribute('aria-pressed') === 'true';
    const query = normalize($('#search').value.trim());
    let count = 0;
    for (const card of cards) {
      const text = card.querySelector('.edit').dataset.title + ' ' + card.querySelector('p').textContent;
      card.hidden = (pinned && card.dataset.pinned !== '1') || !normalize(text).includes(query);
      if (!card.hidden) count++;
    }
    $('#total').textContent = (query ? 'Kết quả' : pinned ? 'Đã ghim' : 'Tất cả') + ' (' + count + ')';
    $('#empty').hidden = count > 0;
  }
  $('#search').oninput = filter;
  $('#filter').onclick = function () {
    this.setAttribute('aria-pressed', this.getAttribute('aria-pressed') !== 'true');
    filter();
  };
  function update() {
    const size = [...content.value].length;
    $('#count').textContent = size + ' / 2000';
    content.setCustomValidity(!content.value.trim() ? 'Nhập nội dung ghi chú.' : size > 2000 ? 'Tối đa 2000 ký tự.' : '');
  }
  content.oninput = update;
  function openEditor(button) {
    editor.action = button ? button.dataset.path : '/add_note';
    $('#heading').textContent = button ? 'Chỉnh sửa ghi chú' : 'Tạo ghi chú';
    $('#created').textContent = button ? 'Ngày tạo · ' + button.dataset.created : '';
    $('#title').value = button ? button.dataset.title : '';
    content.value = button ? button.closest('article').querySelector('p').textContent : '';
    update();
    dialog.showModal();
  }
  $('#create').onclick = () => openEditor();
  $('#close').onclick = () => dialog.close();
  for (const card of cards) {
    const edit = card.querySelector('.edit');
    edit.onclick = () => openEditor(edit);
    card.querySelector('p').onclick = edit.onclick;
    card.querySelector('.delete').onsubmit = () => confirm('Xóa ghi chú này? Bạn không thể hoàn tác.');
  }
  filter();
}
