import { createApp } from 'vue';
import App from './App.vue';
import router from './router';
import './style.css'; // переконайся, що старі центровані стилі там очищені

const app = createApp(App);
app.use(router);
app.mount('#app');
