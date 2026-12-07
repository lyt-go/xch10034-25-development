import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import AnimalDiseaseDashboard from '@/views/AnimalDiseaseDashboard.vue'
import MailingWorkbench from '@/views/MailingWorkbench.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/dashboard', name: 'dashboard', component: AnimalDiseaseDashboard },
    { path: '/mailing', name: 'mailing', component: MailingWorkbench },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
