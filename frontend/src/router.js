import { createRouter, createWebHistory } from 'vue-router';

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('./views/HomeView.vue'),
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
});

router.beforeEach((to, from, next) => {
  const hasToken = !!localStorage.getItem('auth_token');
  if (to.meta.requiresAdmin && !hasToken) {
    next('/admin/login');
  } else {
    next();
  }
});

export default router;