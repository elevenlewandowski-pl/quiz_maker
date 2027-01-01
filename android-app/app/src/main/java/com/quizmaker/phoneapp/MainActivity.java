package com.quizmaker.phoneapp;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

public final class MainActivity extends Activity {
    private static final String PREFERENCES = "quiz_maker_phone";
    private static final String SERVER_KEY = "server_origin";
    private static final int PICK_IMAGE_REQUEST = 4201;
    private static final int PURPLE = Color.rgb(84, 35, 165);
    private static final int DARK_PURPLE = Color.rgb(53, 17, 111);
    private static final int PAPER = Color.rgb(243, 244, 251);
    private static final int INK = Color.rgb(32, 36, 58);
    private static final int MUTED = Color.rgb(104, 112, 138);

    private SharedPreferences preferences;
    private String serverOrigin;
    private WebView webView;
    private EditText serverInput;
    private ProgressBar progressBar;
    private TextView errorText;
    private ValueCallback<Uri[]> fileChooserCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        preferences = getSharedPreferences(PREFERENCES, MODE_PRIVATE);
        serverOrigin = preferences.getString(SERVER_KEY, "");
        WindowSetup.apply(this);
        if (serverOrigin.isEmpty()) {
            showServerSetup("");
        } else {
            showQuizMaker();
        }
    }

    private int dp(float value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private TextView text(String value, float size, int color) {
        TextView view = new TextView(this);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        return view;
    }

    private Button button(String label) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextColor(Color.WHITE);
        button.setBackgroundTintList(ColorStateList.valueOf(PURPLE));
        button.setMinHeight(dp(48));
        return button;
    }

    private LinearLayout column() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    private LinearLayout header() {
        LinearLayout bar = new LinearLayout(this);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(18), dp(10), dp(12), dp(10));
        bar.setBackgroundColor(Color.WHITE);

        TextView title = text("Quiz Maker", 18, INK);
        title.setTypeface(null, android.graphics.Typeface.BOLD);
        bar.addView(title, new LinearLayout.LayoutParams(0, dp(48), 1));

        Button change = new Button(this);
        change.setText("Server");
        change.setTextSize(13);
        change.setTextColor(PURPLE);
        change.setBackgroundTintList(ColorStateList.valueOf(Color.WHITE));
        change.setOnClickListener(view -> showServerSetup(""));
        bar.addView(change, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(48)
        ));
        return bar;
    }

    private void showServerSetup(String error) {
        destroyWebView();
        LinearLayout root = column();
        root.setBackgroundColor(PAPER);
        root.addView(header());

        ScrollView scroll = new ScrollView(this);
        scroll.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1
        ));

        LinearLayout content = column();
        content.setPadding(dp(24), dp(28), dp(24), dp(32));
        TextView eyebrow = text("PHONE APP SETUP", 12, PURPLE);
        eyebrow.setTypeface(null, android.graphics.Typeface.BOLD);
        content.addView(eyebrow);

        TextView title = text("Connect to your Quiz Maker", 27, INK);
        title.setTypeface(null, android.graphics.Typeface.BOLD);
        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
        );
        titleParams.topMargin = dp(8);
        content.addView(title, titleParams);

        TextView description = text(
                "Enter the secure HTTPS address where Quiz Maker is running. "
                        + "The address is saved on this phone, and you can change it later.",
                15,
                MUTED
        );
        description.setLineSpacing(dp(3), 1.0f);
        LinearLayout.LayoutParams descriptionParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
        );
        descriptionParams.topMargin = dp(10);
        content.addView(description, descriptionParams);

        serverInput = new EditText(this);
        serverInput.setSingleLine(true);
        serverInput.setTextSize(15);
        serverInput.setTextColor(INK);
        serverInput.setHintTextColor(MUTED);
        serverInput.setHint("https://your-quiz-maker.example");
        serverInput.setInputType(
                android.text.InputType.TYPE_CLASS_TEXT
                        | android.text.InputType.TYPE_TEXT_VARIATION_URI
        );
        serverInput.setPadding(dp(14), 0, dp(14), 0);
        serverInput.setBackgroundTintList(ColorStateList.valueOf(PURPLE));
        if (!serverOrigin.isEmpty()) {
            serverInput.setText(serverOrigin);
        }
        LinearLayout.LayoutParams inputParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(54)
        );
        inputParams.topMargin = dp(24);
        content.addView(serverInput, inputParams);

        TextView validation = text(error, 13, Color.rgb(170, 45, 50));
        validation.setVisibility(error.isEmpty() ? View.GONE : View.VISIBLE);
        LinearLayout.LayoutParams validationParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
        );
        validationParams.topMargin = dp(8);
        content.addView(validation, validationParams);

        Button connect = button("Open Quiz Maker");
        LinearLayout.LayoutParams connectParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(52)
        );
        connectParams.topMargin = dp(16);
        content.addView(connect, connectParams);
        connect.setOnClickListener(view -> {
            String normalized = normalizeServerOrigin(serverInput.getText().toString());
            if (normalized == null) {
                validation.setText(
                        "Enter a valid HTTPS address, such as https://quiz.example.com."
                );
                validation.setVisibility(View.VISIBLE);
                return;
            }
            serverOrigin = normalized;
            preferences.edit().putString(SERVER_KEY, serverOrigin).apply();
            showQuizMaker();
        });

        TextView note = text(
                "If you use a temporary public tunnel, enter its current URL. "
                        + "It may change when the tunnel restarts.",
                12,
                MUTED
        );
        note.setLineSpacing(dp(2), 1.0f);
        LinearLayout.LayoutParams noteParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT
        );
        noteParams.topMargin = dp(18);
        content.addView(note, noteParams);
        scroll.addView(content);
        setContentView(root);
    }

    private String normalizeServerOrigin(String input) {
        try {
            Uri uri = Uri.parse(input.trim());
            if (!"https".equalsIgnoreCase(uri.getScheme())
                    || uri.getHost() == null
                    || uri.getHost().isEmpty()
                    || uri.getUserInfo() != null
                    || uri.getQuery() != null
                    || uri.getFragment() != null) {
                return null;
            }
            return new Uri.Builder()
                    .scheme("https")
                    .encodedAuthority(uri.getEncodedAuthority())
                    .build()
                    .toString();
        } catch (IllegalArgumentException error) {
            return null;
        }
    }

    private void showQuizMaker() {
        LinearLayout root = column();
        root.setBackgroundColor(PAPER);
        root.addView(header());

        progressBar = new ProgressBar(
                this, null, android.R.attr.progressBarStyleHorizontal
        );
        progressBar.setMax(100);
        progressBar.setProgressTintList(ColorStateList.valueOf(PURPLE));
        progressBar.setVisibility(View.GONE);
        root.addView(progressBar, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(3)
        ));

        FrameLayout content = new FrameLayout(this);
        root.addView(content, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1
        ));
        webView = new WebView(this);
        webView.setBackgroundColor(PAPER);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setSupportMultipleWindows(false);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(webView, false);

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(
                    WebView view, WebResourceRequest request
            ) {
                Uri target = request.getUrl();
                if (isInternalUrl(target)) {
                    return false;
                }
                if ("https".equalsIgnoreCase(target.getScheme())) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, target));
                    } catch (ActivityNotFoundException error) {
                        Toast.makeText(
                                MainActivity.this,
                                "No browser is available for that link.",
                                Toast.LENGTH_LONG
                        ).show();
                    }
                    return true;
                }
                Toast.makeText(
                        MainActivity.this,
                        "Only secure HTTPS pages can be opened.",
                        Toast.LENGTH_LONG
                ).show();
                return true;
            }

            @Override
            public void onPageStarted(
                    WebView view, String url, android.graphics.Bitmap icon
            ) {
                progressBar.setVisibility(View.VISIBLE);
                errorText.setVisibility(View.GONE);
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                progressBar.setVisibility(View.GONE);
            }

            @Override
            public void onReceivedError(
                    WebView view, WebResourceRequest request, WebResourceError error
            ) {
                if (request.isForMainFrame()) {
                    progressBar.setVisibility(View.GONE);
                    errorText.setText(
                            "Quiz Maker could not be reached. Check the saved address "
                                    + "and your internet connection."
                    );
                    errorText.setVisibility(View.VISIBLE);
                }
            }
        });
        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onProgressChanged(WebView view, int newProgress) {
                progressBar.setProgress(newProgress);
            }

            @Override
            public boolean onShowFileChooser(
                    WebView view,
                    ValueCallback<Uri[]> callback,
                    FileChooserParams params
            ) {
                if (fileChooserCallback != null) {
                    fileChooserCallback.onReceiveValue(null);
                }
                fileChooserCallback = callback;
                Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                String[] acceptedTypes = params.getAcceptTypes();
                String mimeType = acceptedTypes.length > 0
                        ? acceptedTypes[0]
                        : "image/*";
                if (mimeType == null || mimeType.isEmpty() || "*/*".equals(mimeType)) {
                    mimeType = "image/*";
                }
                intent.setType(mimeType);
                try {
                    startActivityForResult(intent, PICK_IMAGE_REQUEST);
                    return true;
                } catch (ActivityNotFoundException error) {
                    fileChooserCallback = null;
                    Toast.makeText(
                            MainActivity.this,
                            "No file picker is available on this device.",
                            Toast.LENGTH_LONG
                    ).show();
                    return false;
                }
            }
        });
        content.addView(webView, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));

        errorText = text("", 15, MUTED);
        errorText.setGravity(Gravity.CENTER);
        errorText.setPadding(dp(28), dp(28), dp(28), dp(28));
        errorText.setBackgroundColor(PAPER);
        errorText.setVisibility(View.GONE);
        content.addView(errorText, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
        ));

        setContentView(root);
        webView.loadUrl(serverOrigin + "/phone-app/");
    }

    private boolean isInternalUrl(Uri target) {
        Uri origin = Uri.parse(serverOrigin);
        return "https".equalsIgnoreCase(target.getScheme())
                && origin.getHost() != null
                && origin.getHost().equalsIgnoreCase(target.getHost())
                && origin.getPort() == target.getPort();
    }

    private void destroyWebView() {
        if (fileChooserCallback != null) {
            fileChooserCallback.onReceiveValue(null);
            fileChooserCallback = null;
        }
        if (webView != null) {
            webView.stopLoading();
            webView.destroy();
            webView = null;
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != PICK_IMAGE_REQUEST || fileChooserCallback == null) {
            return;
        }
        Uri selected = resultCode == RESULT_OK && data != null
                ? data.getData()
                : null;
        fileChooserCallback.onReceiveValue(
                selected == null ? null : new Uri[]{selected}
        );
        fileChooserCallback = null;
    }

    @Override
    public void onBackPressed() {
        if (webView != null && webView.canGoBack()) {
            webView.goBack();
            return;
        }
        super.onBackPressed();
    }

    @Override
    protected void onDestroy() {
        destroyWebView();
        super.onDestroy();
    }

    private static final class WindowSetup {
        private static void apply(Activity activity) {
            activity.getWindow().setStatusBarColor(DARK_PURPLE);
            activity.getWindow().setNavigationBarColor(PAPER);
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                View decor = activity.getWindow().getDecorView();
                decor.setSystemUiVisibility(
                        decor.getSystemUiVisibility()
                                | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
                );
            }
        }
    }
}
