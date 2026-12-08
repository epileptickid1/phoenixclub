<template>
  <section class="contacts" aria-labelledby="contacts-title">
    <header class="contacts-header">
      <h1 id="contacts-title">Контакти</h1>
      <p>Усі контактні дані й графік роботи на цій сторінці вигадані.</p>
    </header>

    <dl class="contact-list">
      <div>
        <dt>Адреса</dt>
        <dd>м. Київ, вул. Піксельна, 12</dd>
      </div>
      <div>
        <dt>Телефон</dt>
        <dd>+380 (00) 000-00-00</dd>
      </div>
      <div>
        <dt>Електронна пошта</dt>
        <dd>hello@phoenixclub.example</dd>
      </div>
      <div>
        <dt>Графік роботи</dt>
        <dd>Пн–Пт, 10:00–19:00<br />Сб–Нд, 11:00–17:00</dd>
      </div>
    </dl>
  </section>
</template>

<style scoped>
.contacts {
  max-width: 720px;
  margin: 0 auto;
  border: 1px solid var(--border);
  border-block-start: 4px solid var(--accent-orange);
}

.contacts-header {
  padding: clamp(20px, 5vw, 40px);
  background: #fff5eb;
}

.contacts-header h1 {
  margin-bottom: 10px;
  font-size: clamp(1.85rem, 5vw, 2.6rem);
  line-height: 1.15;
}

.contacts-header p {
  max-width: 42ch;
  color: #694533;
  line-height: 1.55;
}

.contact-list {
  padding: 0 clamp(20px, 5vw, 40px);
}

.contact-list div {
  display: grid;
  grid-template-columns: minmax(9rem, .65fr) minmax(0, 1fr);
  gap: 8px 18px;
  padding-block: 17px;
  line-height: 1.5;
}

.contact-list div + div { border-block-start: 1px solid var(--border); }
.contact-list dt { color: var(--text-muted); font-weight: 600; }
.contact-list dd { overflow-wrap: anywhere; }

@media (max-width: 520px) {
  .contact-list div { grid-template-columns: 1fr; }
}
</style>
