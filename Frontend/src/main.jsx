import { createRoot } from 'react-dom/client'
import './index.css'
import AppRoute from './app/routes/AppRoute.jsx'
import {Provider} from "react-redux"
import store from './app/store.jsx'
  import { ToastContainer } from 'react-toastify';


createRoot(document.getElementById('root')).render(
    <Provider store={store}>
        <ToastContainer
          position="top-right"
          autoClose={5000}
          closeOnClick
          pauseOnHover
          newestOnTop
          hideProgressBar
          toastClassName="resolvenet-toast"
          bodyClassName="resolvenet-toast-body"
        />
        <AppRoute/>
    </Provider>
    

    
)
