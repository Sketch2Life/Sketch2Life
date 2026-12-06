package com.sketch2life.parentexpo.dev

import android.os.Build
import android.os.Bundle
import android.util.SparseArray
import com.facebook.react.ReactActivity
import com.facebook.react.ReactActivityDelegate
import com.facebook.react.defaults.DefaultNewArchitectureEntryPoint.fabricEnabled
import com.facebook.react.defaults.DefaultReactActivityDelegate
import com.facebook.react.modules.core.PermissionListener
import expo.modules.ReactActivityDelegateWrapper

class MainActivity : ReactActivity() {
  private val permissionListeners = SparseArray<PermissionListener>()

  // RN 0.76 defers this callback until the next onResume. A permission request that
  // does not pause the Activity can then leave Expo's camera request pending forever.
  override fun requestPermissions(
    permissions: Array<String>, requestCode: Int, listener: PermissionListener?
  ) {
    permissionListeners.put(requestCode, listener)
    super.requestPermissions(permissions, requestCode)
  }

  override fun onRequestPermissionsResult(
    requestCode: Int, permissions: Array<String>, grantResults: IntArray
  ) {
    val listener = permissionListeners[requestCode]
    if (listener == null) {
      super.onRequestPermissionsResult(requestCode, permissions, grantResults)
      return
    }
    permissionListeners.remove(requestCode)
    listener.onRequestPermissionsResult(requestCode, permissions, grantResults)
  }

  override fun onCreate(savedInstanceState: Bundle?) {
    setTheme(R.style.AppTheme)
    super.onCreate(null)
  }

  override fun getMainComponentName(): String = "main"

  override fun createReactActivityDelegate(): ReactActivityDelegate =
    ReactActivityDelegateWrapper(this, BuildConfig.IS_NEW_ARCHITECTURE_ENABLED,
      object : DefaultReactActivityDelegate(this, mainComponentName, fabricEnabled) {})

  override fun invokeDefaultOnBackPressed() {
    if (Build.VERSION.SDK_INT <= Build.VERSION_CODES.R) {
      if (!moveTaskToBack(false)) super.invokeDefaultOnBackPressed()
      return
    }
    super.invokeDefaultOnBackPressed()
  }
}
