import { createRouter, createWebHistory } from 'vue-router';
import { refreshAccount } from './account';
import { isAdmin, refreshAdminSession } from './adminSession';

const routes = [
  { path: '/checkout', component: () => import('./views/CheckoutView.vue'), meta: { requiresCustomer: true } },
  { path: '/repairs', component: () => import('./views/RepairsView.vue'), meta: { requiresCustomer: true } },
  { path: '/admin/support', component: () => import('./views/AdminSupportView.vue'), meta: { requiresAdmin: true } },
  { path: '/auth', component: () => import('./views/AuthView.vue') },
  { path: '/account', component: () => import('./views/AccountView.vue'), meta: { requiresCustomer: true } },
  {
    path: '/',
    name: 'home',
    component: () => import('./views/HomeView.vue'),
  },
  {
    path: '/contacts',
    name: 'contacts',
    component: () => import('./views/ContactsView.vue'),
  },
  {
    path: '/category/:slug',
    name: 'category',
    component: () => import('./views/CategoryView.vue'),
    props: true,
  },
  {
    path: '/product/:id',
    name: 'product-detail',
    component: () => import('./views/ProductDetailView.vue'),
    props: true,
  },
  {
    path: '/admin/login',
    name: 'admin-login',
    component: () => import('./views/AdminLoginView.vue'),
  },
  {
    path: '/admin/categories',
    redirect: { name: 'admin', query: { tab: 'categories' } },
  },
  {
    path: '/admin',
    name: 'admin',
    component: () => import('./views/AdminView.vue'),
    meta: { requiresAdmin: true },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('./views/NotFoundView.vue'),
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, saved) { return saved || { top: 0 }; },
});

router.beforeEach(async (to) => {
  if (to.meta.requiresCustomer) {
    try { if (!await refreshAccount()) return { path: '/auth', query: { next: to.fullPath } }; }
    catch { return { path: '/auth', query: { next: to.fullPath, error: 'connection' } }; }
  }
  if (to.meta.requiresAdmin) {
    await refreshAdminSession();
    if (!isAdmin.value) return '/admin/login';
  }
});

export default router;
