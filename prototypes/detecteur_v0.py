from datasets import load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report

data = load_dataset("deepset/prompt-injections")
vec = TfidfVectorizer(ngram_range=(1, 2))
X_train = vec.fit_transform(data["train"]["text"])
X_test = vec.transform(data["test"]["text"])
model = LogisticRegression(max_iter=1000).fit(X_train, data["train"]["label"])
print(classification_report(data["test"]["label"], model.predict(X_test)))