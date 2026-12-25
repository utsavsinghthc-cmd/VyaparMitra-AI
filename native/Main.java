package com.utsavsingh.vyaparmitraai;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;
import android.view.*;
import android.content.Intent;
import android.net.Uri;

public class Main extends Activity {
 private WebView web;
 private static final String HOME="https://vyaparmitra-ai.rightghost65536.chatgpt.site";
 public void onCreate(Bundle state){
  super.onCreate(state);
  LinearLayout box=new LinearLayout(this);
  box.setOrientation(LinearLayout.VERTICAL);
  box.setOnApplyWindowInsetsListener((v,i)->{v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());return i;});
  setContentView(box);
  TextView splash=new TextView(this);
  splash.setGravity(Gravity.CENTER);
  splash.setText("VyaparMitra AI\n\nDesigned & Developed by Utsav Singh");
  splash.setTextSize(19);splash.setTextColor(0xffffffff);splash.setBackgroundColor(0xff103e33);
  box.addView(splash,-1,-1);
  web=new WebView(this);
  web.getSettings().setJavaScriptEnabled(true);
  web.getSettings().setDomStorageEnabled(true);
  web.getSettings().setAllowFileAccess(false);
  web.getSettings().setAllowContentAccess(false);
  web.setWebChromeClient(new WebChromeClient());
  web.setWebViewClient(new WebViewClient(){
   public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){
    return !r.getUrl().toString().startsWith(HOME+"/");
   }
   public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError error){
    if(r.isForMainFrame()){
     box.removeAllViews();
     Button retry=new Button(Main.this);
     retry.setText("Offline • Tap to reconnect");
     retry.setOnClickListener(v->{box.removeAllViews();box.addView(web,-1,-1);web.loadUrl(HOME+"/dashboard");});
     box.addView(retry,-1,-1);
    }
   }
  });
  splash.postDelayed(()->{box.removeAllViews();box.addView(web,-1,-1);web.loadUrl(HOME+"/dashboard");},850);
 }
 public void onBackPressed(){if(web.canGoBack())web.goBack();else super.onBackPressed();}
}
